using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Rendering;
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

		private RectTransform gridRoot;

		private Text monthLabelText;

		private readonly Image[] cellBackgrounds;

		private readonly Text[] cellTexts;

		private Style style;

		private int language;

		private float gridWidth;

		private int monthStartWeekday;

		private RectTransform panelRoot;

		private Vector2Int[] arinVisits;

		private readonly List<Image> arinMarkers;

		private readonly List<int> arinCellIndices;

		public float CardWidth { get; private set; }

		public unsafe void Init(RectTransform parent, Style calendarStyle)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_195d: Unknown result type (might be due to invalid IL or missing references)
			//IL_1962: Expected Obj, but got Unknown
			//IL_1971: Expected VT, but got Obj
			//IL_19bc: Unknown result type (might be due to invalid IL or missing references)
			//IL_19c1: Expected Obj, but got Unknown
			//IL_19fd: Expected F4, but got I
			//IL_1a1a: Expected F4, but got I
			//IL_0021: Expected VT, but got Obj
			//IL_004c: Expected VT, but got Obj
			//IL_0101: Expected I, but got Obj
			//IL_011a: Expected VT, but got Obj
			//IL_007f: Expected I, but got Obj
			//IL_008f: Expected Obj, but got I
			//IL_00b5: Expected VT, but got Obj
			//IL_0149: Expected I, but got Obj
			//IL_014f: Expected Obj, but got I
			//IL_015f: Expected VT, but got Obj
			//IL_018c: Expected VT, but got F4
			//IL_019e: Expected VT, but got F4
			//IL_01ab: Expected VT, but got F4
			//IL_01bd: Expected VT, but got F4
			//IL_01c3: Unknown result type (might be due to invalid IL or missing references)
			//IL_01c8: Expected Obj, but got Unknown
			//IL_027c: Expected Obj, but got I
			//IL_029d: Expected Obj, but got I
			//IL_02dc: Expected Obj, but got I
			//IL_0300: Expected Obj, but got I
			//IL_1b35: Expected VT, but got Obj
			//IL_0332: Expected I, but got Obj
			//IL_0342: Expected Obj, but got I
			//IL_0357: Expected VT, but got I
			//IL_03ba: Expected F4, but got I4
			//IL_02c0: Expected F4, but got I
			//IL_0373: Expected VT, but got Ref
			//IL_0384: Expected Obj, but got I
			//IL_087c: Expected F4, but got I
			//IL_03f0: Expected I, but got Obj
			//IL_0400: Expected Obj, but got I
			//IL_1c9b: Expected VT, but got Obj
			//IL_04fe: Expected F4, but got I
			//IL_041c: Expected VT, but got Ref
			//IL_042d: Expected Obj, but got I
			//IL_08c0: Expected VT, but got Obj
			//IL_1bf7: Expected F4, but got VT
			//IL_1c17: Expected I, but got Obj
			//IL_1c2d: Expected VT, but got Obj
			//IL_0478: Expected I, but got Obj
			//IL_0488: Expected Obj, but got I
			//IL_08db: Expected VT, but got F4
			//IL_08e8: Expected VT, but got F4
			//IL_04a7: Expected Obj, but got I
			//IL_04c5: Expected F4, but got I
			//IL_08fa: Expected VT, but got F4
			//IL_0907: Expected VT, but got F4
			//IL_0637: Expected Obj, but got I
			//IL_0644: Expected VT, but got Obj
			//IL_0919: Expected VT, but got F4
			//IL_0542: Expected I, but got Obj
			//IL_0558: Expected VT, but got Obj
			//IL_06b8: Expected I, but got Obj
			//IL_06c8: Expected Obj, but got I
			//IL_0940: Expected VT, but got Obj
			//IL_097c: Expected VT, but got Obj
			//IL_0683: Expected F4, but got VT
			//IL_0598: Expected I, but got Obj
			//IL_059e: Expected Obj, but got I
			//IL_05af: Expected VT, but got Obj
			//IL_06e4: Expected VT, but got Ref
			//IL_06f5: Expected Obj, but got I
			//IL_071d: Expected I, but got Obj
			//IL_072d: Expected Obj, but got I
			//IL_05ca: Expected VT, but got F4
			//IL_05da: Expected F4, but got I
			//IL_05e8: Expected VT, but got Ref
			//IL_0751: Expected Obj, but got I
			//IL_0765: Expected F4, but got I
			//IL_07ad: Expected F4, but got VT
			//IL_0867: Expected F4, but got I
			//IL_061d: Expected VT, but got Obj
			//IL_0a4a: Expected I, but got Obj
			//IL_0a63: Expected VT, but got Obj
			//IL_09af: Expected I, but got Obj
			//IL_09bf: Expected Obj, but got I
			//IL_07df: Expected I, but got Obj
			//IL_07f5: Expected VT, but got Obj
			//IL_0a9a: Expected I, but got Obj
			//IL_0aa0: Expected Obj, but got I
			//IL_0ab0: Expected VT, but got Obj
			//IL_0818: Expected Obj, but got I
			//IL_0add: Expected VT, but got F4
			//IL_0aef: Expected VT, but got F4
			//IL_0afc: Expected VT, but got F4
			//IL_0b2d: Expected VT, but got F4
			//IL_0b3a: Expected VT, but got F4
			//IL_0b68: Expected I, but got Obj
			//IL_0b7a: Expected VT, but got Obj
			//IL_0bb1: Expected I, but got Obj
			//IL_0bb7: Expected Obj, but got I
			//IL_0bc4: Expected VT, but got Obj
			//IL_0be2: Expected F4, but got I
			//IL_0bf7: Expected F4, but got I
			//IL_0c7c: Expected F4, but got I
			//IL_0c67: Expected F4, but got I
			//IL_0cce: Expected F4, but got I
			//IL_0d08: Expected Obj, but got I4
			//IL_0d15: Expected VT, but got Obj
			//IL_0cb9: Expected F4, but got I
			//IL_0d2b: Expected I, but got Obj
			//IL_0d4b: Expected Obj, but got I
			//IL_0d81: Expected VT, but got Obj
			//IL_0db1: Expected Obj, but got I
			//IL_0db9: Expected VT, but got Obj
			//IL_0ddc: Expected F4, but got I
			//IL_0de4: Expected I, but got Obj
			//IL_0df4: Expected Obj, but got I
			//IL_0e18: Expected Obj, but got I
			//IL_0e65: Expected VT, but got Obj
			//IL_0e94: Expected VT, but got Obj
			//IL_0f56: Expected I, but got Obj
			//IL_0f6f: Expected VT, but got Obj
			//IL_0ec7: Expected I, but got Obj
			//IL_0ed7: Expected Obj, but got I
			//IL_0fb8: Expected I, but got Obj
			//IL_0fd2: Expected VT, but got Obj
			//IL_1013: Expected I, but got Obj
			//IL_102a: Expected VT, but got Obj
			//IL_1047: Expected VT, but got F4
			//IL_106e: Expected I, but got Obj
			//IL_1076: Expected Obj, but got F4
			//IL_1085: Expected VT, but got Obj
			//IL_10a2: Expected VT, but got F4
			//IL_10c9: Expected I, but got Obj
			//IL_10d1: Expected Obj, but got F4
			//IL_10e0: Expected VT, but got Obj
			//IL_10fd: Expected VT, but got F4
			//IL_1124: Expected I, but got Obj
			//IL_112c: Expected Obj, but got F4
			//IL_113b: Expected VT, but got Obj
			//IL_1158: Expected VT, but got F4
			//IL_11ac: Expected I, but got Obj
			//IL_11b4: Expected Obj, but got F4
			//IL_11c3: Expected VT, but got Obj
			//IL_11e0: Expected VT, but got F4
			//IL_1204: Expected I, but got Obj
			//IL_120c: Expected Obj, but got F4
			//IL_1dd9: Expected VT, but got Obj
			//IL_123d: Expected I, but got Obj
			//IL_1245: Expected Obj, but got F4
			//IL_1254: Expected VT, but got Obj
			//IL_138b: Expected VT, but got Obj
			//IL_128d: Expected I, but got Obj
			//IL_12a1: Expected VT, but got Obj
			//IL_13ca: Expected I4, but got VT
			//IL_12d8: Expected I, but got Obj
			//IL_12de: Expected Obj, but got I
			//IL_12eb: Expected VT, but got Obj
			//IL_13fb: Expected Obj, but got I4
			//IL_1403: Expected Obj, but got I4
			//IL_140b: Expected VT, but got Obj
			//IL_1301: Expected I, but got Obj
			//IL_130f: Expected Obj, but got Ref
			//IL_131f: Expected F4, but got I
			//IL_133f: Expected Obj, but got I
			//IL_1359: Expected VT, but got Obj
			//IL_1433: Expected VT, but got F4
			//IL_1448: Expected F4, but got I
			//IL_1455: Expected VT, but got F4
			//IL_14b8: Expected VT, but got Obj
			//IL_14e3: Expected VT, but got Obj
			//IL_157b: Expected VT, but got Obj
			//IL_1516: Expected I, but got Obj
			//IL_1526: Expected Obj, but got I
			//IL_162a: Expected I, but got Obj
			//IL_1642: Expected VT, but got Obj
			//IL_15a9: Expected I, but got Obj
			//IL_15b9: Expected Obj, but got I
			//IL_1671: Expected I, but got Obj
			//IL_1686: Expected VT, but got Obj
			//IL_16ce: Expected I, but got Obj
			//IL_16d4: Expected Obj, but got I
			//IL_16e1: Expected VT, but got Obj
			//IL_16f7: Expected I, but got Obj
			//IL_1705: Expected Obj, but got Ref
			//IL_1715: Expected F4, but got I
			//IL_1735: Expected Obj, but got I
			//IL_174f: Expected VT, but got Obj
			//IL_1769: Expected Obj, but got I
			//IL_1782: Expected VT, but got Obj
			//IL_1798: Expected I, but got Obj
			//IL_17a8: Expected Obj, but got I
			//IL_180a: Expected F4, but got I
			//IL_1861: Expected VT, but got Obj
			//IL_1e56: Expected I, but got Obj
			//IL_1e76: Expected F4, but got I
			//IL_1e96: Expected Obj, but got I
			//IL_1ead: Expected VT, but got Obj
			//IL_188e: Expected VT, but got F4
			//IL_1ec8: Expected VT, but got F4
			//IL_1eda: Expected VT, but got F4
			//IL_1eed: Expected I, but got Obj
			//IL_1f0d: Expected F4, but got I
			//IL_1f1a: Expected VT, but got F4
			//IL_1f34: Expected Obj, but got I
			//IL_1f5e: Expected Obj, but got F4
			//IL_1f6b: Expected VT, but got Obj
			//IL_189b: Expected I, but got Obj
			//IL_18ab: Expected Obj, but got I
			//IL_1917: Expected Obj, but got I
			object obj2 = default;
			object obj = (object)(&obj2);
			object obj3 = this + 192;
			style = (Style)calendarStyle.font;
			_ = 0;
			_ = calendarStyle.normalTextColor;
			_ = calendarStyle.dimTextColor;
			_ = calendarStyle.saturdayTextColor;
			_ = calendarStyle.sundayTextColor;
			_ = calendarStyle.normalCellColor;
			_ = calendarStyle.highlightCellColor;
			object obj4 = calendarStyle - -128;
			_ = calendarStyle.cellSize;
			obj3 = obj4;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rbx_v2+10]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rbx_v2+20]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rbx_v2+40]");
			float num = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rbx_v2+30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rbx_v2+50]");
			float num2 = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rbx_v2+40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rbx_v2+50]");
			_ = 0;
			int num3 = PlayerPrefs.GetInt("Language", 1);
			language = num3;
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			Type[] array2 = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			RectTransform component;
			float num6 = default;
			bool flag5;
			bool flag7;
			float num9;
			nint num5;
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num4 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v984 @ rdx_v158 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj5 = default;
					bool flag2 = obj5 == null;
					array2 = null;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type = default;
						throw type;
					}
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject("CalendarPanel", array);
				bool flag3 = (object)gameObject == null;
				num5 = unchecked((nint)null);
				text = "CalendarPanel";
				array2 = array;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag3)
				{
					component = gameObject.GetComponent<RectTransform>();
					bool flag4 = (object)component == null;
					num5 = unchecked((nint)null);
					text = (string)0;
					array2 = array;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						component.SetParent(parent, worldPositionStays: false);
						component.anchorMin = (Vector2)num6;
						component.anchorMax = (Vector2)num6;
						component.pivot = (Vector2)num6;
						component.anchoredPosition = (Vector2)num6;
						UnityEngine.Object obj6 = (UnityEngine.Object)(this + 304);
						panelRoot = component;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B0]");
						num2 = 0f * 7f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B8]");
						float num7 = 0f * 6f;
						CardWidth = (gridWidth = num7 + num2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+C4]");
						if ((nint)0 == 0)
						{
							flag5 = false;
							array2 = null;
						}
						else
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
							bool flag6 = (UnityEngine.Object)0 != null;
							flag5 = flag6;
							array2 = null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
							obj6 = (UnityEngine.Object)0;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+C4]");
						if ((nint)0 == 0)
						{
							flag7 = false;
						}
						else
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
							bool flag8 = (UnityEngine.Object)0 != null;
							bool flag9 = !flag8;
							array2 = null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
							obj6 = (UnityEngine.Object)0;
							flag7 = flag8;
							if (!flag9)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
								bool flag10 = (nint)0 == 0;
								num5 = unchecked((nint)null);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
								text = (string)0;
								array2 = null;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
								runtimeTypeHandle = (RuntimeTypeHandle)0;
								if (flag10)
								{
									goto IL_194b;
								}
								runtimeTypeHandle = (RuntimeTypeHandle)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 105));
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
								Rect rect = ((Sprite)0).rect;
								float num8 = num6;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+118]");
								num9 = num8 - 0f;
								array2 = null;
								flag7 = flag8;
								goto IL_1b3a;
							}
						}
						num9 = 110f;
						runtimeTypeHandle = (RuntimeTypeHandle)obj6;
						goto IL_1b3a;
					}
				}
			}
			goto IL_194b;
			IL_1b3a:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B8]");
			float num10 = 0f * 5f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B4]");
			float num11 = 0f * 6f;
			float num12 = num10 + num11;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+C4]");
			bool flag11 = (nint)0 == 0;
			float num13;
			if (!flag11)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B8]");
				num13 = 0f;
			}
			else
			{
				num13 = 0f;
			}
			float num14 = num9 + 10f;
			num2 = num13 + num13;
			float num15 = num14 + 50f;
			float num16 = num15 + 10f;
			float num17 = num16 + num12;
			float num18 = num17 + num2;
			if (!flag11)
			{
				num18 += 24f;
			}
			if (flag5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
				bool flag12 = (nint)0 == 0;
				num5 = unchecked((nint)null);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
				text = (string)0;
				if (flag12)
				{
					goto IL_194b;
				}
				runtimeTypeHandle = (RuntimeTypeHandle)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 105));
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
				Rect rect2 = ((Sprite)0).rect;
				num18 = num6;
				array2 = null;
			}
			float num19 = num18 * 0.5f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+C4]");
			if ((nint)0 == 0)
			{
				goto IL_086c;
			}
			float num20;
			if (flag5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
				bool flag13 = (nint)0 == 0;
				num5 = unchecked((nint)null);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
				text = (string)0;
				if (flag13)
				{
					goto IL_194b;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
				Rect rect3 = ((Sprite)0).rect;
				CardWidth = num6;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
				num = 0f;
				num20 = num6;
			}
			else
			{
				num2 = (CardWidth = gridWidth + 48f);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+C8]");
				num = 0f;
				num20 = num2;
			}
			Color color = default;
			float topY = default;
			Color color2 = default;
			Image image = CreatePanel(component, "Card", num20, (float)color, topY, color2);
			bool flag14 = (object)image == null;
			float num21 = num20;
			num5 = unchecked((nint)null);
			text = (string)(object)component;
			array2 = (Type[])(object)"Card";
			runtimeTypeHandle = (RuntimeTypeHandle)this;
			if (!flag14)
			{
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+108]");
					image.sprite = (Sprite)0;
					array2 = null;
					runtimeTypeHandle = (RuntimeTypeHandle)image;
					goto IL_0649;
				}
				GameObject gameObject2 = image.gameObject;
				bool flag15 = (object)gameObject2 == null;
				num21 = num20;
				num5 = unchecked((nint)null);
				text = null;
				array2 = (Type[])(object)"Card";
				runtimeTypeHandle = (RuntimeTypeHandle)image;
				if (!flag15)
				{
					Shadow shadow = gameObject2.AddComponent<Shadow>();
					bool flag16 = (object)shadow == null;
					num21 = num20;
					num = -8f;
					num5 = unchecked((nint)null);
					text = (string)0;
					array2 = (Type[])(object)"Card";
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
					if (!flag16)
					{
						shadow.effectDistance = (Vector2)num6;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45030]");
						num2 = 0f;
						Color effectColor = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 105));
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45030]");
						_ = 0;
						shadow.effectColor = effectColor;
						num = -8f;
						array2 = null;
						runtimeTypeHandle = (RuntimeTypeHandle)shadow;
						goto IL_0649;
					}
				}
			}
			goto IL_194b;
			IL_086c:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+50]");
			num2 = 0f;
			goto IL_1c3b;
			IL_1c3b:
			Text text2 = (monthLabelText = CreateLabel(component, "MonthLabel", 50, color));
			bool flag17 = (object)monthLabelText == null;
			num5 = 50;
			text = (string)(object)text2;
			array2 = (Type[])(object)"MonthLabel";
			runtimeTypeHandle = (RuntimeTypeHandle)monthLabelText;
			if (!flag17)
			{
				RectTransform rectTransform = monthLabelText.rectTransform;
				bool flag18 = (object)rectTransform == null;
				num5 = 50;
				text = null;
				array2 = (Type[])(object)"MonthLabel";
				runtimeTypeHandle = (RuntimeTypeHandle)monthLabelText;
				if (!flag18)
				{
					rectTransform.anchorMin = (Vector2)num6;
					rectTransform.anchorMax = (Vector2)num6;
					rectTransform.pivot = (Vector2)num6;
					rectTransform.anchoredPosition = (Vector2)num6;
					rectTransform.sizeDelta = (Vector2)num6;
					Type[] array3 = new Type[1];
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					bool flag19 = array3 == null;
					num2 = num6;
					num5 = 50;
					text = null;
					array2 = null;
					runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
					if (!flag19)
					{
						if ((object)typeFromHandle2 != null)
						{
							nint num22 = (nint)array3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2159 @ rdx_v135 (Il2CppClass<System.Type[]>)+40]");
							object obj7 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj8 = default;
							bool flag20 = obj8 == null;
							num2 = num6;
							num5 = 50;
							array2 = null;
							Type type2 = typeFromHandle2;
							if (flag20)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								Type type3 = default;
								throw type3;
							}
						}
						array3[0] = typeFromHandle2;
						GameObject gameObject3 = new GameObject("WeekdayHeader", array3);
						bool flag21 = (object)gameObject3 == null;
						num2 = num6;
						num5 = unchecked((nint)null);
						text = "WeekdayHeader";
						array2 = array3;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
						if (!flag21)
						{
							RectTransform component2 = gameObject3.GetComponent<RectTransform>();
							bool flag22 = (object)component2 == null;
							num2 = num6;
							num5 = unchecked((nint)null);
							text = (string)0;
							array2 = array3;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
							if (!flag22)
							{
								component2.SetParent(component, worldPositionStays: false);
								component2.anchorMin = (Vector2)num6;
								component2.anchorMax = (Vector2)num6;
								component2.pivot = (Vector2)num6;
								float num23 = num19 - num9;
								num = num23 - 10f;
								component2.anchoredPosition = (Vector2)num6;
								component2.sizeDelta = (Vector2)num6;
								GameObject gameObject4 = component2.gameObject;
								bool flag23 = (object)gameObject4 == null;
								num2 = num6;
								num5 = unchecked((nint)null);
								text = null;
								array2 = null;
								runtimeTypeHandle = (RuntimeTypeHandle)component2;
								if (!flag23)
								{
									HorizontalLayoutGroup horizontalLayoutGroup = gameObject4.AddComponent<HorizontalLayoutGroup>();
									bool flag24 = (object)horizontalLayoutGroup == null;
									num2 = num6;
									num5 = unchecked((nint)null);
									text = (string)0;
									array2 = null;
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject4;
									if (!flag24)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B8]");
										num = 0f;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B8]");
										horizontalLayoutGroup.spacing = 0f;
										horizontalLayoutGroup.childAlignment = TextAnchor.MiddleCenter;
										horizontalLayoutGroup.childControlWidth = true;
										horizontalLayoutGroup.childControlHeight = true;
										horizontalLayoutGroup.childForceExpandWidth = false;
										horizontalLayoutGroup.childForceExpandHeight = false;
										_ = 0;
										object obj11 = default;
										Type type5 = default;
										int num32 = default;
										object obj13 = default;
										Type type7 = default;
										object obj15 = default;
										Text text11 = default;
										object obj18 = default;
										object obj21 = default;
										Image image4 = default;
										object obj23 = default;
										while (true)
										{
											int num24 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 119));
											string text3 = ((int*)num24)->ToString();
											string text4 = "Weekday_" + text3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+C4]");
											if ((nint)0 != 0)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+50]");
												num2 = 0f;
											}
											else
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+60]");
												num2 = 0f;
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v12 @ rbp_v1+77]");
											if ((nint)0 != 0)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v12 @ rbp_v1+77]");
												if ((nint)0 == 6)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+70]");
													num2 = 0f;
												}
											}
											else
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+80]");
												num2 = 0f;
											}
											Text text5 = CreateLabel(component2, text4, 28, color);
											int num25 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 119));
											string text6 = ((int*)num25)->ToString();
											string text7 = "ui.weekday." + text6;
											string text8 = UIText.Get(text7, language);
											bool flag25 = (object)text5 == null;
											num5 = 28;
											text = (string)language;
											array2 = null;
											runtimeTypeHandle = (RuntimeTypeHandle)text7;
											if (flag25)
											{
												break;
											}
											nint num26 = (nint)text5;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2341 @ r8_v45 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
											num5 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2341 @ r8_v45 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
											array2 = (Type[])0;
											text5.text = text8;
											GameObject gameObject5 = text5.gameObject;
											bool flag26 = (object)gameObject5 == null;
											text = null;
											runtimeTypeHandle = (RuntimeTypeHandle)text5;
											if (flag26)
											{
												break;
											}
											LayoutElement layoutElement = gameObject5.AddComponent<LayoutElement>();
											bool flag27 = (object)layoutElement == null;
											text = (string)0;
											runtimeTypeHandle = (RuntimeTypeHandle)gameObject5;
											if (flag27)
											{
												break;
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B0]");
											layoutElement.preferredWidth = 0f;
											nint num27 = (nint)layoutElement;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2350 @ r8_v49 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
											array2 = (Type[])0;
											layoutElement.preferredHeight = 50f;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v12 @ rbp_v1+77]");
											object obj9 = (nint)0 + (nint)1;
											bool flag28 = (nint)obj9 < 7;
											num = 50f;
											if (flag28)
											{
												continue;
											}
											Type[] array4 = new Type[1];
											Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
											bool flag29 = array4 == null;
											num = 50f;
											text = null;
											runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
											if (flag29)
											{
												break;
											}
											if ((object)typeFromHandle3 != null)
											{
												nint num28 = (nint)array4;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2382 @ rdx_v133 (Il2CppClass<System.Type[]>)+40]");
												object obj10 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
												bool flag30 = obj11 == null;
												num = 50f;
												Type type4 = typeFromHandle3;
												if (flag30)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
													throw type5;
												}
											}
											array4[0] = typeFromHandle3;
											GameObject gameObject6 = new GameObject("Grid", array4);
											bool flag31 = (object)gameObject6 == null;
											num = 50f;
											num5 = unchecked((nint)null);
											text = "Grid";
											array2 = array4;
											runtimeTypeHandle = (RuntimeTypeHandle)gameObject6;
											if (flag31)
											{
												break;
											}
											RectTransform rectTransform2 = (gridRoot = gameObject6.GetComponent<RectTransform>());
											bool flag32 = (object)gridRoot == null;
											num = 50f;
											num5 = unchecked((nint)null);
											text = (string)(object)rectTransform2;
											array2 = array4;
											runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
											if (flag32)
											{
												break;
											}
											gridRoot.SetParent(component, worldPositionStays: false);
											bool flag33 = (object)gridRoot == null;
											num = 50f;
											num5 = unchecked((nint)null);
											text = (string)(object)component;
											array2 = null;
											runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
											if (flag33)
											{
												break;
											}
											gridRoot.anchorMin = (Vector2)num6;
											bool flag34 = (object)gridRoot == null;
											num = 50f;
											num2 = num6;
											num5 = unchecked((nint)null);
											text = (string)num6;
											array2 = null;
											runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
											if (flag34)
											{
												break;
											}
											gridRoot.anchorMax = (Vector2)num6;
											bool flag35 = (object)gridRoot == null;
											num = 50f;
											num2 = num6;
											num5 = unchecked((nint)null);
											text = (string)num6;
											array2 = null;
											runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
											if (flag35)
											{
												break;
											}
											gridRoot.pivot = (Vector2)num6;
											bool flag36 = (object)gridRoot == null;
											num = 50f;
											num2 = num6;
											num5 = unchecked((nint)null);
											text = (string)num6;
											array2 = null;
											runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
											if (flag36)
											{
												break;
											}
											gridRoot.anchoredPosition = (Vector2)num6;
											float num29 = num13 + num13;
											float num30 = num13 + num13;
											num2 = num29 + gridWidth;
											num = num30 + num12;
											bool flag37 = (object)gridRoot == null;
											num5 = unchecked((nint)null);
											text = (string)num6;
											array2 = null;
											runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
											if (flag37)
											{
												break;
											}
											gridRoot.sizeDelta = (Vector2)num6;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+C4]");
											bool flag38 = (nint)0 == 0;
											num2 = num6;
											num5 = unchecked((nint)null);
											text = (string)num6;
											array2 = null;
											if (!flag38)
											{
												bool flag39 = (object)gridRoot == null;
												num2 = num6;
												num5 = unchecked((nint)null);
												text = (string)num6;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
												if (flag39)
												{
													break;
												}
												GameObject gameObject7 = gridRoot.gameObject;
												bool flag40 = (object)gameObject7 == null;
												num2 = num6;
												num5 = unchecked((nint)null);
												text = null;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
												if (flag40)
												{
													break;
												}
												Image image2 = gameObject7.AddComponent<Image>();
												bool flag41 = (object)image2 == null;
												num2 = num6;
												num5 = unchecked((nint)null);
												text = (string)0;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject7;
												if (flag41)
												{
													break;
												}
												nint num31 = (nint)image2;
												text = (string)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 105));
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+D8]");
												num2 = 0f;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2447 @ r8_v77 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
												num5 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2447 @ r8_v77 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
												array2 = (Type[])0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+D8]");
												_ = 0;
												image2.color = (Color)text;
											}
											bool flag42 = (object)gridRoot == null;
											runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
											if (flag42)
											{
												break;
											}
											GameObject gameObject8 = gridRoot.gameObject;
											bool flag43 = (object)gameObject8 == null;
											text = null;
											runtimeTypeHandle = (RuntimeTypeHandle)gridRoot;
											if (flag43)
											{
												break;
											}
											GridLayoutGroup gridLayoutGroup = gameObject8.AddComponent<GridLayoutGroup>();
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
											RectOffset rectOffset = new RectOffset(num32, num32, num32, (int)color);
											bool flag44 = (object)gridLayoutGroup == null;
											num2 = num13;
											num5 = num32;
											text = (string)num32;
											array2 = (Type[])num32;
											runtimeTypeHandle = (RuntimeTypeHandle)rectOffset;
											if (flag44)
											{
												break;
											}
											gridLayoutGroup.padding = rectOffset;
											gridLayoutGroup.cellSize = (Vector2)num6;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+B8]");
											num = 0f;
											gridLayoutGroup.spacing = (Vector2)num6;
											gridLayoutGroup.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
											gridLayoutGroup.constraintCount = 7;
											gridLayoutGroup.childAlignment = TextAnchor.UpperCenter;
											_ = 0;
											num2 = num6;
											num5 = num32;
											while (true)
											{
												int num33 = (int)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 103));
												string text9 = ((int*)num33)->ToString();
												string text10 = "Cell_" + text9;
												Type[] array5 = new Type[2];
												Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
												bool flag45 = array5 == null;
												text = null;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
												if (flag45)
												{
													break;
												}
												if ((object)typeFromHandle4 != null)
												{
													nint num34 = (nint)array5;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2534 @ rdx_v128 (Il2CppClass<System.Type[]>)+40]");
													object obj12 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													bool flag46 = obj13 == null;
													array2 = null;
													Type type6 = typeFromHandle4;
													if (flag46)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														throw type7;
													}
												}
												array5[0] = typeFromHandle4;
												Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
												if ((object)typeFromHandle5 != null)
												{
													nint num35 = (nint)array5;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2562 @ rdx_v126 (Il2CppClass<System.Type[]>)+40]");
													object obj14 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													bool flag47 = obj15 == null;
													array2 = null;
													Type type8 = typeFromHandle5;
													if (flag47)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														throw text11;
													}
												}
												array5[1] = typeFromHandle5;
												GameObject gameObject9 = new GameObject(text10, array5);
												bool flag48 = (object)gameObject9 == null;
												num5 = unchecked((nint)null);
												text = text10;
												array2 = array5;
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject9;
												if (flag48)
												{
													break;
												}
												Transform transform = gameObject9.transform;
												bool flag49 = (object)transform == null;
												num5 = unchecked((nint)null);
												text = null;
												array2 = array5;
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject9;
												if (flag49)
												{
													break;
												}
												transform.SetParent(gridRoot, worldPositionStays: false);
												Image component3 = gameObject9.GetComponent<Image>();
												bool flag50 = (object)component3 == null;
												num5 = unchecked((nint)null);
												text = (string)0;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject9;
												if (flag50)
												{
													break;
												}
												nint num36 = (nint)component3;
												text = (string)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 105));
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+90]");
												num2 = 0f;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2581 @ r8_v70 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
												num5 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2581 @ r8_v70 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
												array2 = (Type[])0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+90]");
												_ = 0;
												component3.color = (Color)text;
												Image[] array6 = cellBackgrounds;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v12 @ rbp_v1+67]");
												object obj16 = 0;
												bool flag51 = cellBackgrounds == null;
												runtimeTypeHandle = (RuntimeTypeHandle)component3;
												if (flag51)
												{
													break;
												}
												nint num37 = (nint)array6;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2582 @ rdx_v112 (Il2CppClass<UnityEngine.UI.Image[]>)+40]");
												object obj17 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
												bool flag52 = obj18 == null;
												Image image3 = component3;
												if (!flag52)
												{
													array6[obj16] = component3;
													RectTransform component4 = gameObject9.GetComponent<RectTransform>();
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+50]");
													num2 = 0f;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+50]");
													_ = 0;
													Text text12 = CreateLabel(component4, "Number", 32, color);
													bool flag53 = (object)text12 == null;
													num5 = 32;
													text = (string)(object)component4;
													array2 = (Type[])(object)"Number";
													runtimeTypeHandle = (RuntimeTypeHandle)this;
													if (flag53)
													{
														break;
													}
													RectTransform rectTransform3 = text12.rectTransform;
													nint num38 = (nint)typeof(Vector2);
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v502 @ rcx_v130 (Il2CppClass<UnityEngine.Vector2>)+B8]");
													nint num39 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ rdx_v118 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
													num = 0f;
													bool flag54 = (object)rectTransform3 == null;
													num5 = 32;
													text = (string)num39;
													array2 = (Type[])(object)"Number";
													runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
													if (flag54)
													{
														break;
													}
													rectTransform3.anchorMin = (Vector2)num6;
													rectTransform3.anchorMax = (Vector2)num6;
													rectTransform3.offsetMin = (Vector2)num6;
													nint num40 = (nint)typeof(Vector2);
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2686 @ rax_v156 (Il2CppClass<UnityEngine.Vector2>)+B8]");
													nint num41 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2687 @ rcx_v139 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
													num = 0f;
													rectTransform3.offsetMax = (Vector2)num6;
													Text[] array7 = cellTexts;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v12 @ rbp_v1+67]");
													object obj19 = 0;
													bool flag55 = cellTexts == null;
													num2 = num6;
													num5 = 32;
													text = (string)num6;
													array2 = null;
													runtimeTypeHandle = (RuntimeTypeHandle)rectTransform3;
													if (flag55)
													{
														break;
													}
													nint num42 = (nint)array7;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2689 @ rdx_v123 (Il2CppClass<UnityEngine.UI.Text[]>)+40]");
													object obj20 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													bool flag56 = obj21 == null;
													num2 = num6;
													num5 = 32;
													array2 = null;
													Text text13 = text12;
													if (!flag56)
													{
														array7[obj19] = text12;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v12 @ rbp_v1+67]");
														object obj22 = (nint)0 + (nint)1;
														bool flag57 = (nint)obj22 < 42;
														num2 = num6;
														num5 = 32;
														if (!flag57)
														{
															return;
														}
														continue;
													}
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
													throw image4;
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												throw obj23;
											}
											break;
										}
									}
								}
							}
						}
					}
				}
			}
			goto IL_194b;
			IL_0832:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+C4]");
			if ((nint)0 == 0)
			{
				goto IL_086c;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+F8]");
			num2 = 0f;
			goto IL_1c3b;
			IL_194b:
			throw new NullReferenceException();
			IL_0649:
			if (!flag7)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+E8]");
				_ = 0;
				Image image5 = CreatePanel(component, "MonthBand", num20, (float)color, topY, color2);
				num21 = num20;
				goto IL_0832;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
			bool flag58 = (nint)0 == 0;
			num21 = num20;
			num5 = unchecked((nint)null);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
			text = (string)0;
			if (!flag58)
			{
				runtimeTypeHandle = (RuntimeTypeHandle)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 105));
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
				Rect rect4 = ((Sprite)0).rect;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
				bool flag59 = (nint)0 == 0;
				num21 = num20;
				num5 = unchecked((nint)null);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
				text = (string)0;
				array2 = null;
				if (!flag59)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
					Rect rect5 = ((Sprite)0).rect;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
					num2 = 0f;
					float num43 = num19;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+118]");
					num = num43 + 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
					_ = 0;
					Image image6 = CreatePanel(component, "MonthBand", rect4.width, (float)color, topY, color2);
					bool flag60 = (object)image6 == null;
					float num44 = num6;
					num21 = rect4.width;
					num5 = unchecked((nint)null);
					text = (string)(object)component;
					array2 = (Type[])(object)"MonthBand";
					runtimeTypeHandle = (RuntimeTypeHandle)this;
					if (!flag60)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+110]");
						image6.sprite = (Sprite)0;
						num44 = num6;
						num21 = rect4.width;
						goto IL_0832;
					}
				}
			}
			goto IL_194b;
		}

		public void SetArinVisitDays(params Vector2Int[] visits)
		{
			arinVisits = visits;
		}

		private Image GetArinMarker(int n)
		{
			//IL_0574: Expected Obj, but got I
			//IL_057c: Expected Obj, but got I4
			//IL_0581: Expected VT, but got Obj
			//IL_0589: Expected Obj, but got I
			//IL_0599: Expected Obj, but got I4
			//IL_051f: Expected VT, but got Obj
			//IL_0027: Expected VT, but got Obj
			//IL_005d: Expected VT, but got Obj
			//IL_0090: Expected I, but got Obj
			//IL_00a0: Expected Obj, but got I
			//IL_00d1: Expected VT, but got Obj
			//IL_0122: Expected VT, but got Obj
			//IL_0150: Expected I, but got Obj
			//IL_0160: Expected Obj, but got I
			//IL_0207: Expected I, but got Obj
			//IL_0218: Expected VT, but got Obj
			//IL_024f: Expected I, but got Obj
			//IL_025c: Expected VT, but got Obj
			//IL_02a9: Expected I, but got Obj
			//IL_02af: Expected Obj, but got I
			//IL_02b7: Expected VT, but got Obj
			//IL_02da: Expected Obj, but got I
			//IL_02e2: Expected I, but got Obj
			//IL_0342: Expected VT, but got Obj
			//IL_038a: Expected Obj, but got I4
			//IL_03ae: Expected VT, but got Obj
			//IL_03fa: Expected Obj, but got I
			//IL_040c: Expected VT, but got Obj
			//IL_0470: Unknown result type (might be due to invalid IL or missing references)
			//IL_0475: Expected Obj, but got Unknown
			//IL_0488: Expected Obj, but got I4
			//IL_0495: Expected VT, but got Obj
			List<Image> list = arinMarkers;
			bool flag = arinMarkers == null;
			IntPtr intPtr = default;
			Type[] array = (Type[])(nint)intPtr;
			string text = (string)n;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)this;
			Type[] array2 = (Type[])(nint)intPtr;
			nint num2 = default;
			nint num = num2;
			string text2 = (string)n;
			if (!flag)
			{
				object obj = default;
				Type type = default;
				object obj3 = default;
				object obj4 = default;
				while (true)
				{
					if (list._size <= n)
					{
						Type[] array3 = new Type[2];
						Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
						bool flag2 = array3 == null;
						array = array2;
						num2 = num;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
						if (flag2)
						{
							break;
						}
						if ((object)typeFromHandle != null)
						{
							nint num3 = (nint)array3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v380 @ rdx_v24 (Il2CppClass<System.Type[]>)+40]");
							text = (string)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							bool flag3 = obj == null;
							array = array2;
							num2 = num;
							runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
							if (flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								throw type;
							}
						}
						if (array3.Length > 0)
						{
							array3[0] = typeFromHandle;
							Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
							if ((object)typeFromHandle2 != null)
							{
								nint num4 = (nint)array3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v447 @ rdx_v22 (Il2CppClass<System.Type[]>)+40]");
								object obj2 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								bool flag4 = obj3 == null;
								array = array2;
								num2 = num;
								Type type2 = typeFromHandle2;
								if (flag4)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									throw obj4;
								}
							}
							if (array3.Length > 1)
							{
								array3[1] = typeFromHandle2;
								GameObject gameObject = new GameObject("ArinMarker", array3);
								bool flag5 = (object)gameObject == null;
								array = array3;
								num2 = unchecked((nint)null);
								text = "ArinMarker";
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (flag5)
								{
									break;
								}
								Transform transform = gameObject.transform;
								bool flag6 = (object)transform == null;
								array = array3;
								num2 = unchecked((nint)null);
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (flag6)
								{
									break;
								}
								transform.SetParent(panelRoot, worldPositionStays: false);
								Image component = gameObject.GetComponent<Image>();
								bool flag7 = (object)component == null;
								array = null;
								num2 = unchecked((nint)null);
								text = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (flag7)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rcx_v1 (Lobby.DateSkip.CalendarGridUI)+48]");
								component.sprite = (Sprite)0;
								nint num5 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v469 @ r8_v6 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
								num2 = 0;
								component.raycastTarget = false;
								gameObject.SetActive(value: false);
								List<object> list2 = (List<object>)(object)arinMarkers;
								bool flag8 = arinMarkers == null;
								array = null;
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)arinMarkers;
								if (flag8)
								{
									break;
								}
								int version = list2._version + 1;
								list2._version = version;
								text = (string)(object)list2._items;
								array = (Type[])list2._size;
								bool flag9 = list2._items == null;
								num2 = 0;
								runtimeTypeHandle = (RuntimeTypeHandle)arinMarkers;
								if (flag9)
								{
									break;
								}
								int size = list2._size;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v232 @ rdx_v29 (System.String)+18]");
								if ((nint)size >= (nint)0)
								{
									((List<object>)(object)arinMarkers).AddWithResize((object)component);
									array = (Type[])0;
									text = (string)(object)component;
									runtimeTypeHandle = (RuntimeTypeHandle)arinMarkers;
								}
								else
								{
									int size2 = list2._size + 1;
									list2._size = size2;
									int size3 = list2._size;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v232 @ rdx_v29 (System.String)+18]");
									if ((nint)size3 >= (nint)0)
									{
										goto IL_05cd;
									}
									object obj5 = list2._items + 32;
									object obj6 = list2._size * 8;
									runtimeTypeHandle = (RuntimeTypeHandle)(obj5 + obj6);
									text = (string)(object)component;
								}
								list = arinMarkers;
								bool flag10 = arinMarkers == null;
								num2 = 0;
								if (flag10)
								{
									break;
								}
								array2 = array;
								num = 0;
								text2 = text;
								continue;
							}
						}
						goto IL_05cd;
					}
					bool flag11 = arinMarkers == null;
					array = array2;
					num2 = num;
					text = text2;
					runtimeTypeHandle = (RuntimeTypeHandle)arinMarkers;
					if (flag11)
					{
						break;
					}
					return arinMarkers[n];
					IL_05cd:
					return (Image)(object)new IndexOutOfRangeException();
				}
			}
			throw new NullReferenceException();
		}

		private void SetCellTextCorner(int index, bool corner)
		{
			Text[] array = cellTexts;
			RectTransform rectTransform = array[index].rectTransform;
			Vector2 vector = default;
			int fontSize;
			if (!corner)
			{
				rectTransform.pivot = vector;
				rectTransform.anchorMin = vector;
				rectTransform.anchorMax = vector;
				rectTransform.offsetMin = vector;
				rectTransform.offsetMax = vector;
				array[index].alignment = TextAnchor.MiddleCenter;
				fontSize = 32;
			}
			else
			{
				rectTransform.anchorMin = vector;
				rectTransform.anchorMax = vector;
				rectTransform.pivot = vector;
				rectTransform.anchoredPosition = vector;
				rectTransform.sizeDelta = vector;
				array[index].alignment = TextAnchor.UpperLeft;
				fontSize = 18;
			}
			array[index].fontSize = fontSize;
		}

		private unsafe void UpdateArinMarkers(int month)
		{
			//IL_003a: Expected I4, but got F4
			//IL_00e1: Expected Obj, but got I
			//IL_00a4: Expected Obj, but got F4
			//IL_0142: Expected Obj, but got I
			//IL_014c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0151: Expected Obj, but got Unknown
			//IL_015a: Unknown result type (might be due to invalid IL or missing references)
			//IL_015f: Expected I4, but got Unknown
			//IL_0213: Expected Obj, but got I
			//IL_024e: Expected VT, but got F4
			//IL_025b: Expected VT, but got F4
			//IL_026d: Expected VT, but got F4
			//IL_02a3: Expected Obj, but got I
			//IL_02b4: Expected VT, but got F4
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18103D1B0");
			List<int>.Enumerator enumerator = default;
			float num = default;
			while (enumerator.MoveNext())
			{
				SetCellTextCorner((int)num, corner: false);
			}
			enumerator.Dispose();
			List<int> list = arinCellIndices;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v173 @ rcx_v7 (System.Collections.Generic.List`1<System.Int32>)+1C]");
			_ = (nint)0 + (nint)1;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator2 = default;
			object obj3 = default;
			float num7 = default;
			while (true)
			{
				if (enumerator2.MoveNext())
				{
					if (num == 0f)
					{
						break;
					}
					GameObject gameObject = ((Component)num).gameObject;
					gameObject.SetActive(value: false);
					continue;
				}
				((List<Image>.Enumerator*)(&enumerator2))->Dispose();
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+48]");
				if (!((UnityEngine.Object)0 != null))
				{
					return;
				}
				Vector2Int[] array = arinVisits;
				int num2 = 0;
				int num3 = 0;
				float screenHeight = num;
				for (int num4 = 0; num4 < array.Length; num4 = num2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v102 @ r12_v5 (UnityEngine.Vector2Int[])+20+v99 @ rsi_v6 (System.Int32)*8]");
					object obj = (nint)0 >> 32;
					object obj2 = obj + monthStartWeekday;
					int num5 = obj2 - 1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v102 @ r12_v5 (UnityEngine.Vector2Int[])+20+v99 @ rsi_v6 (System.Int32)*8]");
					if (0 == (nint)obj3 && num5 <= 41 && !arinCellIndices.Contains(num5))
					{
						int num6 = num3 + 1;
						Image arinMarker = GetArinMarker(num3);
						RectTransform rectTransform = arinMarker.rectTransform;
						Image[] array2 = cellBackgrounds;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rdx_v18 (UnityEngine.UI.Image[])+18+v92 @ r13_v8*8]");
						Transform parent = ((Component)0).transform;
						rectTransform.SetParent(parent, worldPositionStays: false);
						rectTransform.SetSiblingIndex(0);
						rectTransform.anchorMin = (Vector2)num7;
						rectTransform.anchorMax = (Vector2)num7;
						rectTransform.pivot = (Vector2)num7;
						Vector2 mouseClickPosition = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
						rectTransform.anchoredPosition = mouseClickPosition;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+48]");
						Rect rect = ((Sprite)0).rect;
						rectTransform.sizeDelta = (Vector2)num7;
						GameObject gameObject2 = rectTransform.gameObject;
						gameObject2.SetActive(value: true);
						SetCellTextCorner(num5, corner: true);
						arinCellIndices.Add(num5);
						num3 = num6;
						screenHeight = num7;
					}
					num2++;
				}
				return;
			}
			throw new NullReferenceException();
		}

		private unsafe Image CreatePanel(RectTransform parent, string name, float width, float height, float topY, Color color)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_0042: Expected VT, but got Obj
			//IL_0075: Expected I, but got Obj
			//IL_0085: Expected Obj, but got I
			//IL_00ae: Expected VT, but got Obj
			//IL_00ff: Expected VT, but got Obj
			//IL_012d: Expected I, but got Obj
			//IL_013d: Expected Obj, but got I
			//IL_01df: Expected Obj, but got I4
			//IL_01ef: Expected VT, but got Obj
			//IL_022a: Expected Obj, but got I4
			//IL_0230: Expected Obj, but got I
			//IL_0238: Expected VT, but got Obj
			//IL_02d2: Expected Obj, but got I4
			//IL_02d8: Expected Obj, but got I
			//IL_02e0: Expected VT, but got Obj
			//IL_02fb: Expected VT, but got Ref
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = name;
			string text2 = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v180 @ rdx_v27 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag2 = obj == null;
					text = name;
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
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
					if ((object)typeFromHandle2 != null)
					{
						nint num2 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v378 @ rdx_v25 (Il2CppClass<System.Type[]>)+40]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj3 = default;
						bool flag3 = obj3 == null;
						text = name;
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
						text = (string)(object)array;
						object obj5 = 0;
						text2 = name;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag4)
						{
							RectTransform component = gameObject.GetComponent<RectTransform>();
							bool flag5 = (object)component == null;
							text = (string)(object)array;
							obj5 = 0;
							text2 = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag5)
							{
								component.SetParent(parent, worldPositionStays: false);
								Vector2 vector = default;
								component.anchorMin = vector;
								component.anchorMax = vector;
								component.pivot = vector;
								component.anchoredPosition = vector;
								component.sizeDelta = vector;
								Image component2 = gameObject.GetComponent<Image>();
								bool flag6 = (object)component2 == null;
								text = null;
								obj5 = 0;
								text2 = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag6)
								{
									object obj6 = default;
									component2.color = (Color)(&obj6);
									component2.raycastTarget = false;
									return component2;
								}
							}
						}
						goto IL_030e;
					}
				}
				return (Image)(object)new IndexOutOfRangeException();
			}
			goto IL_030e;
			IL_030e:
			throw new NullReferenceException();
		}

		private unsafe Text CreateLabel(Transform parent, string name, int fontSize, Color color)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_004a: Expected VT, but got Obj
			//IL_007d: Expected I, but got Obj
			//IL_008d: Expected Obj, but got I
			//IL_00be: Expected VT, but got Obj
			//IL_0147: Expected VT, but got Obj
			//IL_018f: Expected VT, but got Obj
			//IL_01d2: Expected Obj, but got VT
			//IL_0221: Expected Obj, but got I
			//IL_022a: Expected VT, but got Obj
			//IL_01f9: Expected Obj, but got VT
			//IL_0286: Expected VT, but got Ref
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = name;
			int num = fontSize;
			string text2 = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v162 @ rdx_v21 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag2 = obj == null;
					text = name;
					num = fontSize;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					return (Text)(object)new IndexOutOfRangeException();
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag3 = (object)gameObject == null;
				text = (string)(object)array;
				num = 0;
				text2 = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag3)
				{
					Transform transform = gameObject.transform;
					bool flag4 = (object)transform == null;
					text = (string)(object)array;
					num = 0;
					text2 = null;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						transform.SetParent(parent, worldPositionStays: false);
						Text text3 = gameObject.AddComponent<Text>();
						Font font;
						if ((UnityEngine.Object)style != null)
						{
							font = (Font)style;
							text2 = null;
							runtimeTypeHandle = (RuntimeTypeHandle)style;
						}
						else
						{
							font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
							text2 = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
						}
						bool flag5 = (object)text3 == null;
						text = null;
						num = 0;
						if (!flag5)
						{
							text3.font = font;
							text3.fontSize = fontSize;
							object obj3 = default;
							text3.color = (Color)(&obj3);
							text3.alignment = TextAnchor.MiddleCenter;
							text3.raycastTarget = false;
							return text3;
						}
					}
				}
			}
			throw new NullReferenceException();
		}

		private unsafe Color GetColumnTextColor(int column, Color defaultColor)
		{
			//IL_0080: Expected F4, but got I
			//IL_007b: Expected native int or pointer, but got VT
			//IL_0066: Expected F4, but got I
			//IL_0061: Expected native int or pointer, but got VT
			//IL_0047: Expected native int or pointer, but got VT
			Color color = default;
			switch (column)
			{
			default:
				((Color*)(nint)color)->r = defaultColor.r;
				return color;
			case 6:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rdx (Lobby.DateSkip.CalendarGridUI)+70]");
				((Color*)(nint)color)->r = 0f;
				return color;
			case 0:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rdx (Lobby.DateSkip.CalendarGridUI)+80]");
				((Color*)(nint)color)->r = 0f;
				return color;
			}
		}

		private string GetMonthLabel(int month)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6BB8]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = default;
			string text = num.ToString();
			string key = "ui.month." + text;
			return UIText.Get(key, language);
		}

		public unsafe void Populate(int year, int month, int highlightDay)
		{
			//IL_00a7: Expected Obj, but got I4
			//IL_0104: Expected Obj, but got I4
			//IL_00c1: Expected Obj, but got I4
			//IL_00f6: Expected Obj, but got I4
			//IL_0192: Unknown result type (might be due to invalid IL or missing references)
			//IL_0197: Expected Obj, but got Unknown
			//IL_00e7: Expected Obj, but got I4
			//IL_01fc: Expected VT, but got Ref
			//IL_0221: Expected VT, but got Ref
			//IL_022a: Unknown result type (might be due to invalid IL or missing references)
			//IL_022f: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6BB8]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = default;
			string text = num.ToString();
			string key = "ui.month." + text;
			string text2 = UIText.Get(key, language);
			monthLabelText.text = text2;
			int num2 = (monthStartWeekday = GameCalendar.GetWeekdayIndex(year, month, 1));
			int daysInMonth = GameCalendar.GetDaysInMonth(month);
			bool flag = month == 1;
			int month2 = 12;
			if (!flag)
			{
				month2 = month - 1;
			}
			int daysInMonth2 = GameCalendar.GetDaysInMonth(month2);
			object obj = 0;
			int num3 = daysInMonth;
			int num4 = default;
			object obj10 = default;
			bool flag3;
			do
			{
				object obj3;
				if ((nint)obj >= num2)
				{
					object obj2 = num3 + num2;
					obj3 = ((System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2)) ? ((object)1) : ((object)0));
				}
				else
				{
					obj3 = 0;
				}
				Text[] array = cellTexts;
				string text3 = num4.ToString();
				bool flag2 = (object)array[obj] == null;
				array[obj].text = text3;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ebx\"");
				object obj4 = text3 + obj;
				object obj5 = obj4 >> 2;
				object obj6 = obj5 >> 31;
				object obj7 = obj5 + obj6;
				object obj8 = obj7 * 7;
				object obj9 = obj - obj8;
				if (flag2 || (nint)obj9 != 6)
				{
				}
				if (obj3 == null)
				{
				}
				Text[] array2 = cellTexts;
				array2[obj].color = (Color)(&obj10);
				Image[] array3 = cellBackgrounds;
				array3[obj].color = (Color)(&obj10);
				obj++;
				flag3 = (nint)obj < 42;
				num3 = daysInMonth;
			}
			while (flag3);
			UpdateArinMarkers(month);
			HighlightDay(highlightDay);
		}

		public unsafe void HighlightDay(int day)
		{
			//IL_000f: Expected Obj, but got I4
			//IL_0018: Unknown result type (might be due to invalid IL or missing references)
			//IL_001d: Expected Obj, but got Unknown
			//IL_0043: Expected Obj, but got I4
			//IL_005e: Expected VT, but got Ref
			//IL_0067: Unknown result type (might be due to invalid IL or missing references)
			//IL_006c: Expected Obj, but got Unknown
			//IL_008b: Expected Obj, but got I
			//IL_00b1: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b6: Expected Obj, but got Unknown
			//IL_00d1: Expected VT, but got Ref
			object obj = monthStartWeekday + day;
			object obj2 = obj - 1;
			if ((nint)obj2 <= 41)
			{
				object obj3 = 0;
				object obj4 = default;
				bool flag;
				do
				{
					Image[] array = cellBackgrounds;
					array[obj3].color = (Color)(&obj4);
					obj3++;
					flag = (nint)obj3 < 42;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.CalendarGridUI)+90]");
					obj4 = 0;
				}
				while (flag);
				Image[] array2 = cellBackgrounds;
				object obj5 = obj - 1;
				array2[obj5].color = (Color)(&obj4);
			}
		}

		public CalendarGridUI()
		{
			Image[] array = new Image[42];
			cellBackgrounds = array;
			Text[] array2 = new Text[42];
			cellTexts = array2;
			arinVisits = new Vector2Int[0];
			arinMarkers = new List<Image>();
			arinCellIndices = new List<int>();
		}
	}
}
