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
				//IL_0013: Expected VT, but got I4
				MeasureDetailPage measureDetailPage = _003C_003E4__this;
				Part? part = this.part;
				measureDetailPage._hover = (Part?)(object)0;
			}

			internal void _003CBind_003Eb__3()
			{
				//IL_0018: Expected Obj, but got VT
				//IL_0022: Unknown result type (might be due to invalid IL or missing references)
				//IL_0027: Expected Obj, but got Unknown
				//IL_0043: Unknown result type (might be due to invalid IL or missing references)
				//IL_0048: Expected Obj, but got Unknown
				//IL_0082: Expected VT, but got I4
				MeasureDetailPage measureDetailPage = _003C_003E4__this;
				object obj = (Nullable)measureDetailPage._hover >> 32;
				object obj2 = obj - part;
				bool flag = obj2 == null;
				object obj3 = (Nullable)measureDetailPage._hover & flag;
				if (obj3 != null)
				{
					MeasureDetailPage measureDetailPage2 = _003C_003E4__this;
					measureDetailPage2._hover = (Part?)(object)0;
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

		private unsafe static float Value(Part part, int row, bool now, out string unit)
		{
			//IL_0013: Expected Obj, but got I4
			//IL_0151: Expected Obj, but got I4
			ref string reference = ref *(string*)"mm";
			bool flag = part == Part.BreastLeft;
			float[] array;
			if (!flag)
			{
				object obj = part - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						if (now)
						{
							PlayerData p;
							if (DataManager.instance != null)
							{
								DataManager instance = DataManager.instance;
								p = instance.nowPlayer;
							}
							else
							{
								p = null;
							}
							return MeasureBody.AnalDiameter(p);
						}
						return 24f;
					}
					if (row >= 2)
					{
						reference = ref *(string*)"cm";
					}
					PlayerData p2;
					if (!(DataManager.instance != null))
					{
						p2 = null;
					}
					else
					{
						DataManager instance2 = DataManager.instance;
						p2 = instance2.nowPlayer;
					}
					bool flag2 = row == 0;
					if (!flag2)
					{
						object obj2 = row - 1;
						if (!flag2)
						{
							if ((nint)obj2 != 1)
							{
								if (now)
								{
									return MeasureBody.DepthAroused(p2);
								}
								return 10.5f;
							}
							if (now)
							{
								return MeasureBody.DepthNormal(p2);
							}
							return 7f;
						}
						if (now)
						{
							return MeasureBody.VaginaInner(p2);
						}
						return 18f;
					}
					if (now)
					{
						return MeasureBody.VaginaEntrance(p2);
					}
					return 9f;
				}
				array = MeasureBody.BreastRightFirst;
			}
			else
			{
				array = MeasureBody.BreastLeftFirst;
			}
			return Breast(array[row], row, now);
		}

		private static float Breast(float first, int row, bool now)
		{
			int nippleMasturbations;
			if (now && EroUnlocks.MeasureSnapshot(out var _, out var _, out var boobs, out var nipples))
			{
				if (DataManager.instance != null)
				{
					DataManager instance = DataManager.instance;
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer != null)
					{
						nippleMasturbations = nowPlayer.measureUpperNippleMasturbation;
						goto IL_00bd;
					}
				}
				nippleMasturbations = 0;
				goto IL_00bd;
			}
			float num = default;
			return num;
			IL_00bd:
			float num2 = MeasureBody.BreastGain(row, boobs, nipples, nippleMasturbations);
			return num2 + num;
		}

		private static string WithSize(Part part, int row, float value, string text)
		{
			string text2;
			if (part == Part.Pussy && row <= 1)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6FDB]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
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
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v72 @ rax_v13 (Part[])+20]");
			_part = Part.BreastLeft;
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
			//IL_0121: Expected I4, but got I8
			//IL_010f: Expected I4, but got I8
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
			//IL_006a: Expected VT, but got I4
			//IL_007c: Expected VT, but got I4
			//IL_0085: Expected VT, but got I4
			//IL_0480: Invalid comparison between VT and I4
			//IL_0383: Invalid comparison between VT and I4
			//IL_03bc: Expected Obj, but got I4
			//IL_03c4: Unknown result type (might be due to invalid IL or missing references)
			//IL_03c9: Expected Obj, but got Unknown
			//IL_03d3: Unknown result type (might be due to invalid IL or missing references)
			//IL_03d8: Expected Obj, but got Unknown
			//IL_0368: Unknown result type (might be due to invalid IL or missing references)
			//IL_036d: Expected VT, but got Unknown
			//IL_00e0: Expected VT, but got Obj
			//IL_013d: Expected Obj, but got I
			//IL_0156: Expected VT, but got Ref
			//IL_0186: Expected VT, but got Ref
			//IL_01c5: Unknown result type (might be due to invalid IL or missing references)
			//IL_01ca: Expected Obj, but got Unknown
			//IL_01e9: Unknown result type (might be due to invalid IL or missing references)
			//IL_01ee: Expected Obj, but got Unknown
			//IL_021c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0221: Expected F4, but got Unknown
			//IL_0267: Expected VT, but got Obj
			//IL_02d7: Expected VT, but got Obj
			//IL_0352: Expected VT, but got I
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v203 @ rbp_v4 (System.Int32Enum[])+20+v197 @ rdi_v4 (System.Nullable`1<WRMY.Lobby.MeasureDetailPage+Part>)*4]");
				Part part5 = Part.BreastLeft;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v203 @ rbp_v4 (System.Int32Enum[])+20+v197 @ rdi_v4 (System.Nullable`1<WRMY.Lobby.MeasureDetailPage+Part>)*4]");
				if ((nint)0 != (nint)_part)
				{
					vector = (Vector2)markers2[(int)part5];
					if (markers2[(int)part5] != null && markers[(int)part] != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v456 @ rdx_v14 (UnityEngine.Vector2)+10]");
						Vector3 position = ((Transform)0).position;
						Vector3 vector2 = _root.InverseTransformPoint((Vector3)(&x));
						Vector3 position2 = marker.root.position;
						Vector3 vector3 = _root.InverseTransformPoint((Vector3)(&x2));
						float num2 = vector2.x - vector3.x;
						object obj = obj2 - obj3;
						object obj4 = obj * obj5;
						object obj6 = obj * dir;
						float num3 = num2 * (float)dir;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
						object obj7 = obj6 & 0;
						float num4 = num3 + (float)obj4;
						float num5 = num2 * (float)obj5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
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
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v203 @ rbp_v4 (System.Int32Enum[])+20+v197 @ rdi_v4 (System.Nullable`1<WRMY.Lobby.MeasureDetailPage+Part>)*4]");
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
			//IL_001f: Expected Obj, but got I4
			//IL_0028: Expected Obj, but got I4
			//IL_03fe: Unknown result type (might be due to invalid IL or missing references)
			//IL_0403: Expected Obj, but got Unknown
			//IL_007d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0082: Expected Obj, but got Unknown
			//IL_04d3: Expected VT, but got Ref
			//IL_052a: Expected VT, but got Ref
			//IL_00cc: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d1: Expected Obj, but got Unknown
			//IL_011d: Expected Obj, but got VT
			//IL_0143: Unknown result type (might be due to invalid IL or missing references)
			//IL_0148: Expected Obj, but got Unknown
			//IL_0581: Expected VT, but got Ref
			//IL_05b1: Expected I, but got Obj
			//IL_0319: Expected F4, but got I4
			//IL_01e0: Expected VT, but got Ref
			//IL_06d7: Expected F4, but got VT
			//IL_03cb: Expected VT, but got Ref
			//IL_03e4: Expected F4, but got VT
			//IL_03b9: Expected F4, but got I4
			//IL_020c: Expected VT, but got Ref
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
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						float num5 = num4 * num2;
						float num6 = num5 + num2;
						RectTransform rectTransform = marker.ring.rectTransform;
						nint num7 = (nint)typeof(Vector3);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v315 @ rcx_v49 (Il2CppClass<UnityEngine.Vector3>)+B8]");
						nint num8 = 0;
						float num9 = num10 * 1.5f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v234 @ rdx_v25 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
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

		private unsafe static Color WithAlpha(Color c, float a)
		{
			//IL_0008: Expected native int or pointer, but got VT
			Color color = default;
			float r = default;
			((Color*)(nint)color)->r = r;
			return color;
		}

		private unsafe void Refresh()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0045: Expected Obj, but got I
			//IL_0394: Expected I, but got Obj
			//IL_0234: Expected Obj, but got I
			//IL_062b: Expected I, but got Obj
			//IL_064a: Expected Obj, but got I
			//IL_0544: Expected Obj, but got I4
			//IL_068f: Expected I, but got Obj
			//IL_06f9: Expected I, but got Obj
			//IL_080f: Expected Obj, but got Ref
			//IL_08aa: Expected I, but got Obj
			//IL_0917: Expected I, but got Obj
			//IL_09d6: Expected I, but got Obj
			//IL_0a48: Expected F4, but got VT
			//IL_0a66: Expected Obj, but got I
			//IL_0a80: Expected Obj, but got I
			//IL_0ae7: Expected Obj, but got I
			//IL_0e63: Expected Obj, but got I
			//IL_0e7d: Expected Obj, but got I
			//IL_0e98: Expected Obj, but got I
			//IL_0b85: Expected Obj, but got I
			//IL_0ece: Expected Obj, but got I
			//IL_0ee4: Expected Obj, but got I
			//IL_0b9f: Expected Obj, but got I
			//IL_0bc1: Expected Obj, but got I
			//IL_0bfa: Expected Obj, but got I
			//IL_0c96: Expected Obj, but got I
			//IL_0f60: Expected Obj, but got I4
			//IL_0cb0: Expected Obj, but got I
			//IL_0cd7: Expected Obj, but got I
			//IL_0d26: Expected Obj, but got I
			//IL_0d45: Expected Obj, but got I
			//IL_105c: Expected VT, but got Ref
			//IL_0d5f: Expected Obj, but got I
			//IL_10b8: Expected Obj, but got I4
			//IL_1010: Expected Obj, but got I4
			//IL_0d76: Expected Obj, but got I
			//IL_113a: Expected VT, but got Ref
			//IL_10ee: Expected Obj, but got I4
			//IL_0db3: Expected Obj, but got I
			//IL_0dcd: Expected Obj, but got I
			//IL_0ddd: Expected Obj, but got I
			//IL_136b: Expected F4, but got VT
			//IL_0e27: Expected Obj, but got Ref
			//IL_135d: Expected F4, but got VT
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v59 @ rbx_v1 (UnityEngine.Object)+28]");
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+77]");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1758 @ r8_v87 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2090 @ r8_v76 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
			}
			UnityEngine.Object age = _age;
			if ((object)font != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v278 @ r13_v4 (UnityEngine.Font)+A0]");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2216 @ r8_v74 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
			}
			UnityEngine.Object partName = _partName;
			string[] partKeys = PartKeys;
			Part part = _part;
			string text8 = UIText.Get(partKeys[(int)part]);
			if (_partName != null)
			{
				nint num5 = (nint)partName;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2287 @ r8_v72 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-69]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-65]");
					bool flag8 = false;
					flag5 = flag6;
					goto IL_12ac;
				}
			}
			if ((object)font != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v278 @ r13_v4 (UnityEngine.Font)+1C]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v278 @ r13_v4 (UnityEngine.Font)+20]");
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
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			string text10 = string.Format(format, arg, arg2);
			Text[] head = _head;
			UnityEngine.Object obj6 = head[0];
			string text11 = UIText.Get("measure.table.item");
			if (head[0] != null)
			{
				nint num7 = (nint)obj6;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2458 @ r8_v69 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
			}
			Text[] head2 = _head;
			UnityEngine.Object obj7 = head2[1];
			string text12 = UIText.Get("measure.table.first");
			if (head2[1] != null)
			{
				nint num8 = (nint)obj7;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2517 @ r8_v67 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2625 @ r8_v64 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v398 @ rcx_v79 (UnityEngine.UI.Text[2])+10]");
				object obj9 = 0;
				int num12 = num11;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1113 @ rax_v84+10]");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v398 @ rcx_v79 (UnityEngine.UI.Text[2])+20+v1114 @ rax_v86*8]");
				Set((Text)0, s);
				if (num11 < array.Length)
				{
					float num13 = Value(_part, num11, now: false, out System.Runtime.CompilerServices.Unsafe.As<object, string>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 81)));
					num10 = Value(_part, num11, now: true, out System.Runtime.CompilerServices.Unsafe.As<object, string>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 73)));
					Text[,] cells2 = _cells;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v235 @ rdi_v26 (UnityEngine.UI.Text[2])+10]");
					object obj11 = 0;
					int num14 = num11;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1115 @ rax_v163+10]");
					object obj12 = (nint)num14 * (nint)0;
					string text18 = Format(num13);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-51]");
					string text19 = text18 + (string)0;
					string s2 = WithSize(_part, num11, num13, text19);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v235 @ rdi_v26 (UnityEngine.UI.Text[2])+28+v2818 @ rax_v165*8]");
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v144 (UnityEngine.UI.Text[2])+10]");
					object obj13 = 0;
					int num16 = num11;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1116 @ rax_v171+10]");
					object obj14 = (nint)num16 * (nint)0;
					string text23 = Format(num10);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-51]");
					string text24 = text23 + (string)0;
					string text25 = WithSize(_part, num11, num10, text24);
					string s3 = text25 + text22;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v412 @ rcx_v144 (UnityEngine.UI.Text[2])+30+v3005 @ rax_v173*8]");
					Set((Text)0, s3);
					Text[,] cells4 = _cells;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v400 @ rcx_v150 (UnityEngine.UI.Text[2])+10]");
					object obj15 = 0;
					int num17 = num11;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1117 @ rax_v180+10]");
					object obj16 = (nint)num17 * (nint)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v400 @ rcx_v150 (UnityEngine.UI.Text[2])+30+v3428 @ rax_v182*8]");
					if ((UnityEngine.Object)0 != null)
					{
						Text[,] cells5 = _cells;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v401 @ rcx_v153 (UnityEngine.UI.Text[2])+10]");
						object obj17 = 0;
						int num18 = num11;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1118 @ rax_v185+10]");
						object obj18 = (nint)num18 * (nint)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v401 @ rcx_v153 (UnityEngine.UI.Text[2])+30+v368 @ rax_v187*8]");
						object obj19 = 0;
						float num19 = ((text22.Length <= 0) ? ((float)Navy) : ((float)Pink));
						object obj20 = obj19;
						object obj21 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 57));
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v3561 @ r8_v61+2A8] (should have been resolved before IL gen)");
						num10 = num19;
					}
				}
				else
				{
					Text[,] cells6 = _cells;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v402 @ rcx_v130 (UnityEngine.UI.Text[2])+10]");
					object obj22 = 0;
					int num20 = num11;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1119 @ rax_v154+10]");
					object obj23 = (nint)num20 * (nint)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v402 @ rcx_v130 (UnityEngine.UI.Text[2])+28+v2799 @ rax_v156*8]");
					Set((Text)0, "");
					string cells7 = (string)(object)_cells;
					int stringLength = cells7.Length;
					int num21 = num11;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1120 @ rax_v159 (System.Int32)+10]");
					object obj24 = (nint)num21 * (nint)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v171 @ r9_v14 (System.String)+30+v2833 @ rcx_v134*8]");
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
			//IL_00ea: Expected Obj, but got I
			//IL_01d3: Expected Obj, but got I
			//IL_06f1: Expected Obj, but got I
			//IL_01f2: Expected Obj, but got I
			//IL_016f: Expected Obj, but got I
			//IL_018c: Expected Obj, but got I
			//IL_018c: Expected Obj, but got I
			//IL_01ab: Expected Obj, but got I
			//IL_0207: Expected Obj, but got I
			//IL_02ad: Expected Obj, but got I
			//IL_02cc: Expected Obj, but got I
			//IL_0249: Expected Obj, but got I
			//IL_0266: Expected Obj, but got I
			//IL_0266: Expected Obj, but got I
			//IL_0285: Expected Obj, but got I
			//IL_02ee: Expected Obj, but got I
			//IL_038f: Expected Obj, but got I
			//IL_03ae: Expected Obj, but got I
			//IL_032b: Expected Obj, but got I
			//IL_0348: Expected Obj, but got I
			//IL_0348: Expected Obj, but got I
			//IL_0367: Expected Obj, but got I
			//IL_03c9: Expected Obj, but got I
			//IL_03d9: Unknown result type (might be due to invalid IL or missing references)
			//IL_03de: Expected Obj, but got Unknown
			//IL_047f: Expected Obj, but got I
			//IL_0488: Expected F4, but got I4
			//IL_0491: Expected Obj, but got I4
			//IL_04a3: Expected Obj, but got I4
			//IL_041b: Expected Obj, but got I
			//IL_0438: Expected Obj, but got I
			//IL_0438: Expected Obj, but got I
			//IL_0457: Expected Obj, but got I
			//IL_0600: Expected Obj, but got VT
			//IL_07d9: Unknown result type (might be due to invalid IL or missing references)
			//IL_07de: Expected Obj, but got Unknown
			//IL_0531: Expected F4, but got VT
			//IL_053d: Expected I, but got Obj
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v769 @ rdx_v55+40]");
				if (!((Dictionary<Text, float>)(object)text).ContainsKey((Text)0))
				{
					Text text2 = head2[0];
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v769 @ rdx_v55+40]");
					bool flag = ((Dictionary<Text, float>)(object)text2).ContainsKey((Text)0);
					throw flag;
				}
			}
			array[0] = head2[0];
			Text[,] cells = _cells;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v173 @ rcx_v21 (UnityEngine.UI.Text[2])+20]");
			if ((nint)0 != 0)
			{
				object obj2 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v846 @ rdx_v53+40]");
				Text key = (Text)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v173 @ rcx_v21 (UnityEngine.UI.Text[2])+20]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v846 @ rdx_v53+40]");
				bool flag2 = ((Dictionary<Text, float>)num).ContainsKey((Text)0);
				bool flag3 = !flag2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v173 @ rcx_v21 (UnityEngine.UI.Text[2])+20]");
				Dictionary<Text, float> dictionary = (Dictionary<Text, float>)0;
				if (flag3)
				{
					bool flag4 = dictionary.ContainsKey(key);
					throw flag4;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v173 @ rcx_v21 (UnityEngine.UI.Text[2])+20]");
			array[1] = (Text)0;
			Text[,] cells2 = _cells;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rcx_v24 (UnityEngine.UI.Text[2])+10]");
			object obj3 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v595 @ rax_v36+10]");
			object obj4 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rcx_v24 (UnityEngine.UI.Text[2])+20+v403 @ rdi_v14*8]");
			if ((nint)0 != 0)
			{
				object obj5 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v936 @ rdx_v51+40]");
				Text key2 = (Text)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rcx_v24 (UnityEngine.UI.Text[2])+20+v403 @ rdi_v14*8]");
				nint num2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v936 @ rdx_v51+40]");
				bool flag5 = ((Dictionary<Text, float>)num2).ContainsKey((Text)0);
				bool flag6 = !flag5;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rcx_v24 (UnityEngine.UI.Text[2])+20+v403 @ rdi_v14*8]");
				Dictionary<Text, float> dictionary2 = (Dictionary<Text, float>)0;
				if (flag6)
				{
					bool flag7 = dictionary2.ContainsKey(key2);
					throw flag7;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rcx_v24 (UnityEngine.UI.Text[2])+20+v403 @ rdi_v14*8]");
			array[2] = (Text)0;
			Text[,] cells3 = _cells;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rcx_v27 (UnityEngine.UI.Text[2])+10]");
			object obj6 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v597 @ rax_v39+10]");
			nint num3 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v597 @ rax_v39+10]");
			object obj7 = num3 + 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rcx_v27 (UnityEngine.UI.Text[2])+20+v1049 @ rax_v41*8]");
			if ((nint)0 != 0)
			{
				object obj8 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1060 @ rdx_v49+40]");
				Text key3 = (Text)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rcx_v27 (UnityEngine.UI.Text[2])+20+v1049 @ rax_v41*8]");
				nint num4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1060 @ rdx_v49+40]");
				bool flag8 = ((Dictionary<Text, float>)num4).ContainsKey((Text)0);
				bool flag9 = !flag8;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rcx_v27 (UnityEngine.UI.Text[2])+20+v1049 @ rax_v41*8]");
				Dictionary<Text, float> dictionary3 = (Dictionary<Text, float>)0;
				if (flag9)
				{
					bool flag10 = dictionary3.ContainsKey(key3);
					throw flag10;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rcx_v27 (UnityEngine.UI.Text[2])+20+v1049 @ rax_v41*8]");
			array[3] = (Text)0;
			Text[,] cells4 = _cells;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v176 @ rcx_v30 (UnityEngine.UI.Text[2])+10]");
			object obj9 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v600 @ rax_v44+10]");
			object obj10 = (nint)0 * (nint)2;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v600 @ rax_v44+10]");
			object obj11 = 0 + obj10;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v176 @ rcx_v30 (UnityEngine.UI.Text[2])+20+v1076 @ rax_v45*8]");
			if ((nint)0 != 0)
			{
				object obj12 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1087 @ rdx_v47+40]");
				Text key4 = (Text)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v176 @ rcx_v30 (UnityEngine.UI.Text[2])+20+v1076 @ rax_v45*8]");
				nint num5 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1087 @ rdx_v47+40]");
				bool flag11 = ((Dictionary<Text, float>)num5).ContainsKey((Text)0);
				bool flag12 = !flag11;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v176 @ rcx_v30 (UnityEngine.UI.Text[2])+20+v1076 @ rax_v45*8]");
				Dictionary<Text, float> dictionary4 = (Dictionary<Text, float>)0;
				if (flag12)
				{
					bool flag13 = dictionary4.ContainsKey(key4);
					throw flag13;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v176 @ rcx_v30 (UnityEngine.UI.Text[2])+20+v1076 @ rax_v45*8]");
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
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1225 @ rdx_v45 (Il2CppClass<UnityEngine.Object>)+628] (should have been resolved before IL gen)");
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
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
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
			//IL_0046: Unknown result type (might be due to invalid IL or missing references)
			//IL_004b: Expected Obj, but got Unknown
			RectTransform rectTransform = t.rectTransform;
			Rect rect = rectTransform.rect;
			RectTransform rectTransform2 = t.rectTransform;
			Vector2 pivot = rectTransform2.pivot;
			object obj2 = default;
			object obj = pivot * obj2;
			return x - (float)obj;
		}

		private static string Format(float v)
		{
			//IL_00f3: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f8: Expected Obj, but got Unknown
			//IL_004d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0052: Expected Obj, but got Unknown
			//IL_0267: Expected I, but got Obj
			//IL_0286: Unknown result type (might be due to invalid IL or missing references)
			//IL_028b: Expected Obj, but got Unknown
			//IL_029b: Unknown result type (might be due to invalid IL or missing references)
			//IL_02a0: Expected Obj, but got Unknown
			//IL_0214: Unknown result type (might be due to invalid IL or missing references)
			//IL_0219: Expected Obj, but got Unknown
			//IL_02c7: Invalid comparison between F4 and Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtss2sd xmm0,xmm7\"");
			float num;
			float num2 = default;
			float num3;
			if (!(v < 0f))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1308");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,qword ptr [181F44A50h]\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018052D0B7h\"");
				if (v != 0f)
				{
					num = v + 0.5f;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
					goto IL_0151;
				}
				object obj = num2 & 1;
				bool flag = obj == null;
				num3 = num2;
				if (!flag)
				{
					num3 = num2 + 1f;
				}
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1308");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,qword ptr [181F44A88h]\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018052D0F7h\"");
				if (v != 0f)
				{
					num = v - 0.5f;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1E84");
					goto IL_0151;
				}
				object obj2 = num2 & 1;
				bool flag2 = obj2 == null;
				num3 = num2;
				if (!flag2)
				{
					num3 = num2 - 1f;
				}
			}
			goto IL_0259;
			IL_0259:
			nint num4 = (nint)typeof(Mathf);
			float num5 = num3 - v;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj3 = v & 0;
			float num6 = num3;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj4 = num6 & 0;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4))
			{
				obj3 = obj4;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v116 @ rax_v4 (Il2CppClass<UnityEngine.Mathf>)+B8]");
			nint num7 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj5 = num5 & 0;
			float num8 = (float)obj3 * 1E-06f;
			float num9 = Mathf.Epsilon * 8f;
			if (num8 < num9)
			{
				num8 = num9;
			}
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num8) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj5))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
				int num10 = default;
				return num10.ToString();
			}
			CultureInfo invariantCulture = CultureInfo.InvariantCulture;
			float num11 = default;
			return num11.ToString("0.##", invariantCulture);
			IL_0151:
			num3 = num;
			goto IL_0259;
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
			//IL_00da: Expected VT, but got Ref
			//IL_0126: Expected VT, but got Ref
			//IL_013e: Expected VT, but got Ref
			//IL_02a8: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ad: Expected Obj, but got Unknown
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
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj6 = num8 & 0;
			float num10 = num9 - 20f;
			float num11 = (float)obj6 / (91f / 124f);
			if (num11 > num10)
			{
			}
			Segment(_lineDiag, vector4, vector4);
			Segment(_lineFlat, vector4, vector4);
		}

		private unsafe Vector2 Local(Vector3 world)
		{
			//IL_0045: Expected VT, but got Obj
			//IL_002e: Expected VT, but got Ref
			if ((object)_root != null)
			{
				object obj = default;
				Vector3 vector = _root.InverseTransformPoint((Vector3)(&obj));
				Vector2 result = default;
				return result;
			}
			NullReferenceException ex = new NullReferenceException();
			return (Vector2)ex;
		}

		private unsafe static void Segment(RectTransform seg, Vector2 from, Vector2 to)
		{
			//IL_001c: Expected Obj, but got VT
			//IL_0024: Unknown result type (might be due to invalid IL or missing references)
			//IL_0029: Expected Obj, but got Unknown
			//IL_0148: Expected I, but got Obj
			//IL_0123: Expected VT, but got Ref
			//IL_0134: Expected VT, but got Ref
			object obj = to - from;
			object obj3 = default;
			Vector2 vector = default;
			object obj2 = obj3 - vector;
			seg.anchorMax = vector;
			seg.anchorMin = vector;
			seg.pivot = vector;
			seg.anchoredPosition = from;
			nint num = (nint)typeof(Math);
			object obj4 = obj * obj;
			object obj5 = obj2 * obj2;
			double d = (double)obj4 + (double)obj5;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,xmm2\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v5 (Il2CppClass<System.Math>)+E4]");
			if ((nint)0 <= (nint)0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtpd xmm0,xmm2\"");
			}
			else
			{
				double num2 = Math.Sqrt(d);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsd2ss xmm2,xmm0\"");
			seg.sizeDelta = vector;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3778");
			Vector2 vector2 = default;
			Quaternion quaternion = Quaternion.Euler((Vector3)(&vector2));
			seg.localRotation = (Quaternion)(&vector2);
		}

		private unsafe void Bind()
		{
			//IL_26c5: Expected I, but got Obj
			//IL_2c6d: Expected I, but got Obj
			//IL_06a8: Expected I, but got Obj
			//IL_27d9: Expected Obj, but got I
			//IL_06b5: Expected I, but got Obj
			//IL_0858: Expected Obj, but got I
			//IL_08a1: Expected I, but got Obj
			//IL_08b1: Expected Obj, but got I
			//IL_093a: Expected Obj, but got I4
			//IL_09db: Expected Obj, but got I4
			//IL_09f2: Expected Obj, but got I4
			//IL_0a0e: Expected Obj, but got I4
			//IL_0a7d: Expected Obj, but got I4
			//IL_0b0b: Expected Obj, but got I4
			//IL_0b56: Expected I, but got Obj
			//IL_0b66: Expected Obj, but got I
			//IL_0c02: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c07: Expected Obj, but got Unknown
			//IL_0ce7: Expected I, but got Obj
			//IL_0cf7: Expected Obj, but got I
			//IL_0eb8: Expected I, but got Obj
			//IL_0ec8: Expected Obj, but got I
			//IL_0f11: Expected Obj, but got I
			//IL_0f73: Expected Obj, but got I
			//IL_0fbe: Expected Obj, but got I
			//IL_1083: Expected I, but got Obj
			//IL_1093: Expected Obj, but got I
			//IL_10dc: Expected Obj, but got I
			//IL_113e: Expected Obj, but got I
			//IL_1189: Expected Obj, but got I
			//IL_11f1: Expected Obj, but got I
			//IL_125e: Expected I, but got Obj
			//IL_126e: Expected Obj, but got I
			//IL_12b7: Expected Obj, but got I
			//IL_1319: Expected Obj, but got I
			//IL_1364: Expected Obj, but got I
			//IL_13cc: Expected Obj, but got I
			//IL_1439: Expected I, but got Obj
			//IL_1449: Expected Obj, but got I
			//IL_1492: Expected Obj, but got I
			//IL_14f4: Expected Obj, but got I
			//IL_153f: Expected Obj, but got I
			//IL_15f4: Expected Obj, but got I
			//IL_1621: Expected I, but got Obj
			//IL_1631: Expected Obj, but got I
			//IL_167a: Expected Obj, but got I
			//IL_16dc: Expected Obj, but got I
			//IL_1727: Expected Obj, but got I
			//IL_17d5: Expected Obj, but got I
			//IL_180f: Expected I, but got Obj
			//IL_181f: Expected Obj, but got I
			//IL_1868: Expected Obj, but got I
			//IL_18ca: Expected Obj, but got I
			//IL_1915: Expected Obj, but got I
			//IL_19c3: Expected Obj, but got I
			//IL_19d3: Unknown result type (might be due to invalid IL or missing references)
			//IL_19d8: Expected Obj, but got Unknown
			//IL_1a05: Expected I, but got Obj
			//IL_1a15: Expected Obj, but got I
			//IL_1a5e: Expected Obj, but got I
			//IL_1ac0: Expected Obj, but got I
			//IL_1b0b: Expected Obj, but got I
			//IL_1bb9: Expected Obj, but got I
			//IL_1bc9: Unknown result type (might be due to invalid IL or missing references)
			//IL_1bce: Expected Obj, but got Unknown
			//IL_1bfb: Expected I, but got Obj
			//IL_1c0b: Expected Obj, but got I
			//IL_1c54: Expected Obj, but got I
			//IL_1cb6: Expected Obj, but got I
			//IL_2a7d: Expected Obj, but got I
			//IL_2a8d: Expected Obj, but got I
			//IL_1e60: Unknown result type (might be due to invalid IL or missing references)
			//IL_1e65: Expected Obj, but got Unknown
			//IL_1f08: Expected I4, but got Obj
			//IL_1e4c: Expected F4, but got VT
			//IL_1e52: Expected Obj, but got I
			//IL_1fbf: Expected I, but got Obj
			//IL_247d: Unknown result type (might be due to invalid IL or missing references)
			//IL_2482: Expected Obj, but got Unknown
			//IL_2b05: Expected Obj, but got I
			//IL_2b42: Expected I, but got Obj
			//IL_200e: Expected Obj, but got I
			//IL_2046: Expected Obj, but got I
			//IL_2b7a: Expected I, but got Obj
			//IL_21ee: Unknown result type (might be due to invalid IL or missing references)
			//IL_21f3: Expected Obj, but got Unknown
			//IL_2241: Expected I, but got Obj
			//IL_2251: Expected Obj, but got I
			//IL_22c6: Unknown result type (might be due to invalid IL or missing references)
			//IL_22cb: Expected Obj, but got Unknown
			//IL_22e5: Unknown result type (might be due to invalid IL or missing references)
			//IL_22ea: Expected Obj, but got Unknown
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v250 @ rax_v281 (Il2CppClass<WRMY.Lobby.MeasureDetailPage>)+B8]");
				component = (Component)0;
				if (flag13)
				{
					goto IL_265e;
				}
				nint num3 = (nint)zoom2;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2138 @ r8_v86 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2761 @ rdx_v194 (Il2CppClass<UnityEngine.UI.Text[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag26 = obj3 == null;
					transform4 = transform2;
					action = null;
					Text text4 = text3;
					if (flag26)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2891 @ rdx_v192 (Il2CppClass<UnityEngine.Object>)+40]");
					obj = (UnityEngine.Object)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj5 = default;
					bool flag31 = obj5 == null;
					text5 = (string)(object)text6;
					zoom2 = (UnityEngine.Object)(object)array;
					transform4 = transform2;
					action = (Action)(object)rectTransform;
					component = head2[1];
					if (flag31)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2916 @ rdx_v190 (Il2CppClass<UnityEngine.Object>)+40]");
							object obj6 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj7 = default;
							bool flag35 = obj7 == null;
							text5 = (string)(object)text6;
							zoom2 = (UnityEngine.Object)(object)array;
							transform4 = transform2;
							action = (Action)(object)rectTransform;
							UnityEngine.Object obj8 = head3[2];
							if (flag35)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2220 @ rax_v122 (System.IntPtr)+10]");
								bool flag39 = (nint)0 <= (nint)1;
								text5 = (string)(object)text6;
								transform4 = transform2;
								action = (Action)(object)rectTransform;
								if (!flag39)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28]");
									if ((nint)0 != 0)
									{
										nint num8 = (nint)array;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2944 @ rdx_v188 (Il2CppClass<UnityEngine.Object>)+40]");
										object obj10 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj11 = default;
										bool flag40 = obj11 == null;
										text5 = (string)(object)text6;
										zoom2 = (UnityEngine.Object)(object)array;
										transform4 = transform2;
										action = (Action)(object)rectTransform;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28]");
										UnityEngine.Object obj12 = (UnityEngine.Object)0;
										if (flag40)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28]");
										array[2] = (Text)0;
										component = (Component)(object)_cells;
										bool flag42 = _cells == null;
										text5 = (string)(object)text6;
										zoom2 = (UnityEngine.Object)(object)array;
										transform4 = transform2;
										action = (Action)(object)rectTransform;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28]");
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
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2222 @ rax_v125 (System.IntPtr)+10]");
											bool flag44 = (nint)0 <= (nint)2;
											text5 = (string)(object)text6;
											transform4 = transform2;
											action = (Action)(object)rectTransform;
											if (!flag44)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30]");
												if ((nint)0 != 0)
												{
													nint num9 = (nint)array;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2972 @ rdx_v186 (Il2CppClass<UnityEngine.Object>)+40]");
													object obj14 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj15 = default;
													bool flag45 = obj15 == null;
													text5 = (string)(object)text6;
													zoom2 = (UnityEngine.Object)(object)array;
													transform4 = transform2;
													action = (Action)(object)rectTransform;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30]");
													UnityEngine.Object obj16 = (UnityEngine.Object)0;
													if (flag45)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30]");
													array[3] = (Text)0;
													component = (Component)(object)_cells;
													bool flag47 = _cells == null;
													text5 = (string)(object)text6;
													zoom2 = (UnityEngine.Object)(object)array;
													transform4 = transform2;
													action = (Action)(object)rectTransform;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30]");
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
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2224 @ rax_v128 (System.IntPtr)+10]");
														object obj18 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2224 @ rax_v128 (System.IntPtr)+10]");
														bool flag49 = (nint)0 <= (nint)1;
														text5 = (string)(object)text6;
														transform4 = transform2;
														action = (Action)(object)rectTransform;
														if (!flag49)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v2198 @ rdi_v38*8]");
															if ((nint)0 != 0)
															{
																nint num10 = (nint)array;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3000 @ rdx_v184 (Il2CppClass<UnityEngine.Object>)+40]");
																object obj19 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																object obj20 = default;
																bool flag50 = obj20 == null;
																text5 = (string)(object)text6;
																zoom2 = (UnityEngine.Object)(object)array;
																transform4 = transform2;
																action = (Action)(object)rectTransform;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v2198 @ rdi_v38*8]");
																UnityEngine.Object obj21 = (UnityEngine.Object)0;
																if (flag50)
																{
																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v2198 @ rdi_v38*8]");
																array[4] = (Text)0;
																component = (Component)(object)_cells;
																bool flag52 = _cells == null;
																text5 = (string)(object)text6;
																zoom2 = (UnityEngine.Object)(object)array;
																transform4 = transform2;
																action = (Action)(object)rectTransform;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v2198 @ rdi_v38*8]");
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
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2226 @ rax_v131 (System.IntPtr)+10]");
																	object obj23 = 0;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2226 @ rax_v131 (System.IntPtr)+10]");
																	bool flag54 = (nint)0 <= (nint)2;
																	text5 = (string)(object)text6;
																	transform4 = transform2;
																	action = (Action)(object)rectTransform;
																	if (!flag54)
																	{
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30+v2199 @ rdi_v40*8]");
																		if ((nint)0 != 0)
																		{
																			nint num11 = (nint)array;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3028 @ rdx_v182 (Il2CppClass<UnityEngine.Object>)+40]");
																			object obj24 = 0;
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																			object obj25 = default;
																			bool flag55 = obj25 == null;
																			text5 = (string)(object)text6;
																			zoom2 = (UnityEngine.Object)(object)array;
																			transform4 = transform2;
																			action = (Action)(object)rectTransform;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30+v2199 @ rdi_v40*8]");
																			UnityEngine.Object obj26 = (UnityEngine.Object)0;
																			if (flag55)
																			{
																				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30+v2199 @ rdi_v40*8]");
																			array[5] = (Text)0;
																			component = (Component)(object)_cells;
																			bool flag57 = _cells == null;
																			text5 = (string)(object)text6;
																			zoom2 = (UnityEngine.Object)(object)array;
																			transform4 = transform2;
																			action = (Action)(object)rectTransform;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30+v2199 @ rdi_v40*8]");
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
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2228 @ rax_v134 (System.IntPtr)+10]");
																				bool flag59 = (nint)0 <= (nint)1;
																				text5 = (string)(object)text6;
																				transform4 = transform2;
																				action = (Action)(object)rectTransform;
																				if (!flag59)
																				{
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2228 @ rax_v134 (System.IntPtr)+10]");
																					nint num12 = 0;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2228 @ rax_v134 (System.IntPtr)+10]");
																					object obj28 = num12 + 0;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v3046 @ rdx_v100*8]");
																					if ((nint)0 != 0)
																					{
																						nint num13 = (nint)array;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3057 @ rdx_v180 (Il2CppClass<UnityEngine.Object>)+40]");
																						object obj29 = 0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																						object obj30 = default;
																						bool flag60 = obj30 == null;
																						text5 = (string)(object)text6;
																						zoom2 = (UnityEngine.Object)(object)array;
																						transform4 = transform2;
																						action = (Action)(object)rectTransform;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v3046 @ rdx_v100*8]");
																						UnityEngine.Object obj31 = (UnityEngine.Object)0;
																						if (flag60)
																						{
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v3046 @ rdx_v100*8]");
																						array[6] = (Text)0;
																						component = (Component)(object)_cells;
																						bool flag62 = _cells == null;
																						text5 = (string)(object)text6;
																						zoom2 = (UnityEngine.Object)(object)array;
																						transform4 = transform2;
																						action = (Action)(object)rectTransform;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v3046 @ rdx_v100*8]");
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
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2230 @ rax_v137 (System.IntPtr)+10]");
																							bool flag64 = (nint)0 <= (nint)2;
																							text5 = (string)(object)text6;
																							transform4 = transform2;
																							action = (Action)(object)rectTransform;
																							if (!flag64)
																							{
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2230 @ rax_v137 (System.IntPtr)+10]");
																								object obj33 = (nint)0 + (nint)3;
																								object obj34 = obj33 + obj33;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+v3076 @ rax_v140*8]");
																								if ((nint)0 != 0)
																								{
																									nint num14 = (nint)array;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3087 @ rdx_v178 (Il2CppClass<UnityEngine.Object>)+40]");
																									object obj35 = 0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																									object obj36 = default;
																									bool flag65 = obj36 == null;
																									text5 = (string)(object)text6;
																									zoom2 = (UnityEngine.Object)(object)array;
																									transform4 = transform2;
																									action = (Action)(object)rectTransform;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+v3076 @ rax_v140*8]");
																									UnityEngine.Object obj37 = (UnityEngine.Object)0;
																									if (flag65)
																									{
																										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+v3076 @ rax_v140*8]");
																									array[7] = (Text)0;
																									component = (Component)(object)_cells;
																									bool flag67 = _cells == null;
																									text5 = (string)(object)text6;
																									zoom2 = (UnityEngine.Object)(object)array;
																									transform4 = transform2;
																									action = (Action)(object)rectTransform;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+v3076 @ rax_v140*8]");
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
																										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2233 @ rax_v143 (System.IntPtr)+10]");
																										bool flag69 = (nint)0 <= (nint)1;
																										text5 = (string)(object)text6;
																										transform4 = transform2;
																										action = (Action)(object)rectTransform;
																										if (!flag69)
																										{
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2233 @ rax_v143 (System.IntPtr)+10]");
																											object obj39 = (nint)0 * (nint)2;
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2233 @ rax_v143 (System.IntPtr)+10]");
																											object obj40 = 0 + obj39;
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v3105 @ rax_v144*8]");
																											if ((nint)0 != 0)
																											{
																												nint num15 = (nint)array;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3116 @ rdx_v176 (Il2CppClass<UnityEngine.Object>)+40]");
																												object obj41 = 0;
																												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																												object obj42 = default;
																												bool flag70 = obj42 == null;
																												text5 = (string)(object)text6;
																												zoom2 = (UnityEngine.Object)(object)array;
																												transform4 = transform2;
																												action = (Action)(object)rectTransform;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v3105 @ rax_v144*8]");
																												UnityEngine.Object obj43 = (UnityEngine.Object)0;
																												if (flag70)
																												{
																													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v3105 @ rax_v144*8]");
																												array[8] = (Text)0;
																												component = (Component)(object)_cells;
																												bool flag72 = _cells == null;
																												text5 = (string)(object)text6;
																												zoom2 = (UnityEngine.Object)(object)array;
																												transform4 = transform2;
																												action = (Action)(object)rectTransform;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+28+v3105 @ rax_v144*8]");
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
																													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2235 @ rax_v147 (System.IntPtr)+10]");
																													bool flag74 = (nint)0 <= (nint)2;
																													text5 = (string)(object)text6;
																													transform4 = transform2;
																													action = (Action)(object)rectTransform;
																													if (!flag74)
																													{
																														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2235 @ rax_v147 (System.IntPtr)+10]");
																														object obj45 = (nint)0 * (nint)2;
																														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2235 @ rax_v147 (System.IntPtr)+10]");
																														object obj46 = 0 + obj45;
																														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30+v3134 @ rax_v148*8]");
																														if ((nint)0 != 0)
																														{
																															nint num16 = (nint)array;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3145 @ rdx_v174 (Il2CppClass<UnityEngine.Object>)+40]");
																															object obj47 = 0;
																															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																															object obj48 = default;
																															bool flag75 = obj48 == null;
																															text5 = (string)(object)text6;
																															zoom2 = (UnityEngine.Object)(object)array;
																															transform4 = transform2;
																															action = (Action)(object)rectTransform;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30+v3134 @ rax_v148*8]");
																															object obj49 = 0;
																															if (flag75)
																															{
																																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+30+v3134 @ rax_v148*8]");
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
																																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v789 @ rcx_v31 (UnityEngine.Component)+B8]");
																																object obj50 = 0;
																																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v252 @ rax_v155+48]");
																																obj = (UnityEngine.Object)0;
																																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v252 @ rax_v155+48]");
																																bool flag81 = (nint)0 == 0;
																																transform4 = transform2;
																																if (flag81)
																																{
																																	break;
																																}
																																RectTransform rectTransform6 = rectTransform5;
																																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v785 @ rdx_v28 (UnityEngine.Object)+18]");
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
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3498 @ rcx_v206 (Il2CppClass<WRMY.Lobby.MeasureDetailPage>)+B8]");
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
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v785 @ rdx_v28 (UnityEngine.Object)+18]");
																																		bool flag85 = (nint)rectTransform7 >= 0;
																																		transform4 = transform2;
																																		action = null;
																																		if (flag85)
																																		{
																																			goto IL_284f;
																																		}
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v785 @ rdx_v28 (UnityEngine.Object)+20+v98 @ rbp_v28 (UnityEngine.RectTransform)*8]");
																																		string n2 = "Marker_" + (string)0;
																																		bool flag86 = (object)transform12 == null;
																																		zoom2 = transform12;
																																		transform4 = transform2;
																																		action = null;
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v785 @ rdx_v28 (UnityEngine.Object)+20+v98 @ rbp_v28 (UnityEngine.RectTransform)*8]");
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
																																		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																																		num19 = num20;
																																	}
																																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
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
																																	//IL_0015: Expected Obj, but got I4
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
																																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3699 @ rdx_v147 (Il2CppClass<Marker[]>)+40]");
																																object obj53 = 0;
																																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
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
																																				//IL_0013: Expected VT, but got I4
																																				MeasureDetailPage measureDetailPage = CS_0024_003C_003E8__locals11._003C_003E4__this;
																																				Part? part = CS_0024_003C_003E8__locals11.part;
																																				measureDetailPage._hover = (Part?)(object)0;
																																			};
																																			OnEvent(go, EventTriggerType.PointerEnter, action5);
																																			GameObject go2 = transform17.gameObject;
																																			Action action6 = () =>
																																			{
																																				//IL_0018: Expected Obj, but got VT
																																				//IL_0022: Unknown result type (might be due to invalid IL or missing references)
																																				//IL_0027: Expected Obj, but got Unknown
																																				//IL_0043: Unknown result type (might be due to invalid IL or missing references)
																																				//IL_0048: Expected Obj, but got Unknown
																																				//IL_0082: Expected VT, but got I4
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
																																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1800043E0");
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
			IL_2c4f:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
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
			//IL_0008: Expected Obj, but got Ref
			//IL_1517: Expected I, but got Obj
			//IL_1525: Expected I, but got Obj
			//IL_015c: Expected VT, but got Obj
			//IL_0174: Expected I, but got Obj
			//IL_01ac: Expected I, but got Obj
			//IL_01da: Expected I, but got Obj
			//IL_0259: Expected VT, but got I4
			//IL_0261: Expected I, but got Obj
			//IL_029d: Expected VT, but got I4
			//IL_02a5: Expected I, but got Obj
			//IL_15c2: Expected VT, but got I4
			//IL_15ca: Expected I, but got Obj
			//IL_031d: Expected VT, but got F4
			//IL_032a: Expected VT, but got F4
			//IL_033c: Expected VT, but got F4
			//IL_0349: Expected VT, but got F4
			//IL_0381: Expected VT, but got I4
			//IL_0386: Expected I, but got Obj
			//IL_03e3: Expected VT, but got I4
			//IL_03e8: Expected I, but got Obj
			//IL_0451: Expected I, but got Obj
			//IL_04e3: Expected VT, but got I4
			//IL_04e8: Expected I, but got Obj
			//IL_054d: Expected Obj, but got F4
			//IL_057e: Expected Obj, but got F4
			//IL_0488: Expected VT, but got I4
			//IL_048d: Expected I, but got Obj
			//IL_05c2: Expected VT, but got I4
			//IL_1600: Expected I, but got Obj
			//IL_0620: Expected VT, but got I4
			//IL_065b: Expected VT, but got I4
			//IL_0665: Expected I, but got Obj
			//IL_16d1: Expected Obj, but got F4
			//IL_16d1: Expected I4, but got F4
			//IL_16d1: Expected VT, but got F4
			//IL_16d1: Expected I4, but got F4
			//IL_1714: Expected Obj, but got F4
			//IL_0818: Expected I, but got Obj
			//IL_0851: Expected I, but got Obj
			//IL_0861: Expected Obj, but got I
			//IL_0877: Expected I, but got Obj
			//IL_0880: Expected F4, but got VT
			//IL_088e: Expected VT, but got Ref
			//IL_089e: Expected VT, but got I
			//IL_08fc: Expected I, but got Obj
			//IL_0937: Expected Obj, but got I
			//IL_094d: Expected I, but got Obj
			//IL_095b: Expected VT, but got Ref
			//IL_096b: Expected VT, but got I
			//IL_09bb: Expected Obj, but got F4
			//IL_0a68: Expected VT, but got F4
			//IL_0ab1: Expected I, but got Obj
			//IL_078b: Expected F4, but got I
			//IL_07a5: Expected VT, but got F4
			//IL_07a5: Expected Obj, but got I
			//IL_07ae: Unknown result type (might be due to invalid IL or missing references)
			//IL_07b3: Expected Obj, but got Unknown
			//IL_07c3: Expected VT, but got F4
			//IL_0ad1: Expected VT, but got F4
			//IL_0b14: Expected Obj, but got F4
			//IL_0b14: Expected I4, but got F4
			//IL_0b14: Expected VT, but got F4
			//IL_0b14: Expected I4, but got F4
			//IL_0b58: Expected I, but got Obj
			//IL_0bc0: Expected Obj, but got F4
			//IL_0bc0: Expected I4, but got F4
			//IL_0bc0: Expected VT, but got F4
			//IL_0bc0: Expected I4, but got F4
			//IL_0bf6: Expected Obj, but got F4
			//IL_0c35: Expected I, but got Obj
			//IL_0cc9: Expected I, but got Obj
			//IL_0cd2: Expected Obj, but got I4
			//IL_1799: Expected I, but got Obj
			//IL_0dac: Expected Obj, but got I
			//IL_0de3: Expected F4, but got VT
			//IL_0e2d: Expected Obj, but got F4
			//IL_0e2d: Expected I4, but got F4
			//IL_0e2d: Expected VT, but got F4
			//IL_0e2d: Expected I4, but got F4
			//IL_0e47: Expected Obj, but got I
			//IL_0f0c: Expected I, but got Obj
			//IL_0f15: Expected Obj, but got I4
			//IL_1016: Expected Obj, but got F4
			//IL_1016: Expected I4, but got F4
			//IL_1016: Expected VT, but got I4
			//IL_1016: Expected I4, but got F4
			//IL_1028: Expected Obj, but got I4
			//IL_1055: Expected Obj, but got I
			//IL_1063: Expected Obj, but got I4
			//IL_1877: Expected Obj, but got F4
			//IL_1877: Expected I4, but got F4
			//IL_1877: Expected VT, but got F4
			//IL_1877: Expected I4, but got F4
			//IL_18be: Expected Obj, but got F4
			//IL_18be: Expected I4, but got F4
			//IL_18be: Expected VT, but got F4
			//IL_18be: Expected I4, but got F4
			//IL_18fd: Expected I, but got Obj
			//IL_10d6: Expected Obj, but got F4
			//IL_10d6: Expected I4, but got F4
			//IL_10d6: Expected VT, but got F4
			//IL_10d6: Expected I4, but got F4
			//IL_110c: Expected Obj, but got F4
			//IL_114b: Expected I, but got Obj
			//IL_1182: Expected VT, but got Ref
			//IL_11d0: Expected I, but got Obj
			//IL_11d8: Expected Obj, but got VT
			//IL_11f4: Expected VT, but got Ref
			//IL_1227: Expected VT, but got Ref
			//IL_122f: Expected I, but got Obj
			//IL_127f: Expected Obj, but got F4
			//IL_12d9: Expected I, but got Obj
			//IL_12e9: Expected VT, but got I
			//IL_1305: Expected VT, but got Ref
			//IL_135b: Expected Obj, but got F4
			//IL_135b: Expected I4, but got F4
			//IL_135b: Expected VT, but got F4
			//IL_135b: Expected I4, but got F4
			//IL_139a: Expected I, but got Obj
			//IL_13ec: Expected Obj, but got F4
			//IL_142d: Expected I, but got Obj
			//IL_1451: Expected VT, but got Ref
			//IL_148f: Expected Obj, but got I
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
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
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
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1634 @ rdx_v120 (Il2CppClass<System.Type[]>)+40]");
						nint num2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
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
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_1588;
			IL_1532:
			ex = new NullReferenceException();
			goto IL_1936;
			IL_1573:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v874 @ rdx_v2 (System.String)+18]");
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
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v874 @ rdx_v2 (System.String)+18]");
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
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v472 @ rcx_v139 (UnityEngine.Vector2[])+24+v373 @ rbx_v18 (UnityEngine.Transform)*8]");
									num6 = 0f;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v874 @ rdx_v2 (System.String)+20+v373 @ rbx_v18 (UnityEngine.Transform)*8]");
									CreateMarker(rectTransform, (string)0, (Vector2)num4);
									transform12 = (Transform)(transform12 + 1);
									num5 = num4;
									vector = (Vector2)num4;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v874 @ rdx_v2 (System.String)+20+v373 @ rbx_v18 (UnityEngine.Transform)*8]");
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
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v473 @ rcx_v63 (Il2CppClass<WRMY.Lobby.MeasureDetailPage>)+B8]");
							text = (string)0;
							if (flag22)
							{
								break;
							}
							nint num14 = (nint)image4;
							num5 = (float)Navy;
							Color color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2008 @ r8_v28 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
							vector = (Vector2)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2008 @ r8_v28 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
							num = 0;
							_ = Navy;
							image4.color = color;
							Image image5 = NewImage("LineFlat", (RectTransform)transform6, 1197f, 972f, num7, num8, num9, num10, null);
							nint num15 = (nint)typeof(MeasureDetailPage);
							bool flag23 = (object)image5 == null;
							num11 = 1197f;
							num12 = 972f;
							num6 = 253f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v474 @ rcx_v66 (Il2CppClass<WRMY.Lobby.MeasureDetailPage>)+B8]");
							text = (string)0;
							if (flag23)
							{
								break;
							}
							nint num16 = (nint)image5;
							Color color2 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2017 @ r8_v30 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
							vector = (Vector2)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2017 @ r8_v30 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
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
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+98]");
											object obj5 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+98]");
											if ((nint)0 < (nint)array2.Length)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+98]");
												if ((nint)0 < (nint)array3.Length)
												{
													num5 = (float)Navy;
													_ = Navy;
													Text text6 = NewText(text5, rectTransform4, 608f, num7, num8, num9, num10, 248f, (int)array2[obj5], (Color)16f, (TextAnchor)200, (string)25f);
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+98]");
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
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-80]");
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
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2371 @ r8_v56 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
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
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2378 @ r8_v58 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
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
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
															_ = 0;
															image10.color = color5;
															image10.raycastTarget = true;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-70]");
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
			//IL_005d: Expected Obj, but got F4
			//IL_0074: Expected VT, but got Ref
			//IL_00a1: Expected Obj, but got F4
			//IL_00b8: Expected VT, but got Ref
			//IL_00e5: Expected Obj, but got F4
			//IL_00f6: Expected I, but got Obj
			//IL_0106: Expected Obj, but got I
			//IL_0116: Expected Obj, but got I
			//IL_0123: Expected VT, but got Ref
			//IL_012b: Expected I, but got Obj
			//IL_013b: Expected Obj, but got I
			//IL_014b: Expected Obj, but got I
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
				object obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v249 @ r8_v7 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
				object obj2 = 0;
				image3.color = (Color)(&color);
				nint num2 = (nint)image3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v254 @ r8_v9 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v254 @ r8_v9 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v230 @ rax_v14 (should have been resolved before IL gen)");
			}
		}

		private static RectTransform Place(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00ab: Expected Obj, but got I
			//IL_00b3: Expected VT, but got Obj
			//IL_012c: Expected Obj, but got I4
			//IL_013c: Expected VT, but got Obj
			//IL_0177: Expected Obj, but got I4
			//IL_018d: Expected VT, but got Obj
			//IL_02a6: Expected Obj, but got I4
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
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
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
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
			//IL_002a: Expected F4, but got I4
			//IL_00cd: Expected VT, but got Ref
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
			//IL_024a: Unknown result type (might be due to invalid IL or missing references)
			//IL_024f: Expected Obj, but got Unknown
			//IL_02c6: Expected VT, but got Ref
			//IL_02ec: Expected Obj, but got I4
			//IL_00e5: Expected F4, but got I4
			//IL_0176: Expected F4, but got I4
			//IL_0340: Expected Obj, but got I4
			//IL_01f0: Expected F4, but got I4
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
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm2,ebx\"");
						float num6 = 0f - 31.5f;
						float num7 = (float)num - 31.5f;
						float num8 = num6 * num5;
						float num9 = (float)num - 31.5f;
						float num10 = num7 * num9;
						float num11 = num8 + num10;
						float num12;
						if (!(0f > num11))
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtss xmm0,xmm2\"");
							num12 = 0f;
						}
						else
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B36D8");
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
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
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
			//IL_005a: Expected VT, but got Ref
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
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B990");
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
