using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;

// Reconstructed Lobby.DateSkip.DateSkipController from the recovered
// Assembly-CSharp.dll (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation, DLL
// sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9).
//
// Every Cpp2IL diagnostic marker was removed (the decompiler-issue call sites,
// IL-offset error comments, lost operands, NRE/IndexOutOfRange throw
// artifacts) and the control flow was rebuilt from the raw IL
// (work\tam22\il\DateSkipController.il):
//   - <RunSkip>d__54.MoveNext: exact state machine dispatch (states 0/1/2),
//     startDelay gate, day-step loop (AdvanceGameDate, calendar Populate on
//     month change, HighlightDay, ApplyDecay, UpdateThought, 400-day countdown
//     loop, stepDelay/thoughtChangePause timers, target check, arrival block
//     with arinVisitCount++, AutoSave, countdown=0, SetAffection, PopLoss,
//     arrived=true, SetArrived(true), return false).
//   - Reset(): throw new NotSupportedException() (the IL throws it).
//   - GetPhase/WeekChanged weekday math: the two "imul r8d" magic-multiply
//     instructions lost by Cpp2IL are the signed /7 magic multiplies, so the
//     lifted shifts reconstruct ((weekday - elapsed) % 7 + 7) % 7 + elapsed,
//     returning "middle" (GetPhase) / true (WeekChanged) when that is >= 7.
//   - ThoughtKey: phase table expansion {"forget","middle","after"} /
//     {"middle","after"} / {phase}, level loop _lv{level}.._lv1 then the base
//     key, fallback "dateskip_" + result + "_" + phase.
//   - .ctor defaults from IL (cellSpacing 8, verticalOffset -50,
//     horizontalOffset -220, usePaperStyle true, paperBandOverhang 15,
//     paperCellSpacing 2, startDelay 1.5, stepDelay 0.15,
//     arrivalPauseDuration 1.5, tierMaxAffection {20,50,80,100},
//     tierGraceDays {30,21,14,7}, decayEveryDays 3, decayAmount 1,
//     thoughtChangePause 1.4, previewYear 1, previewMonth 6, previewDay 15,
//     previewArinDay 20, cellSize 80x80).
//
// HYPOTHESIS notes (Cpp2IL lost the operands at these sites; no original
// global-metadata.dat/binaries are available locally):
//   - All 18 Color field defaults in .ctor load from unresolved metadata
//     addresses (181F44CC0/181F450xx "Unmanaged memory load") -> default(Color);
//     Unity serializes the real scene/prefab values over these defaults.
//   - cellSize default was the single lost literal 1120403456 (0x42A00000 =
//     80f) -> new Vector2(80f, 80f).
//   - Start/RebuildPreview arinVisits entries: only the month operands survive
//     in IL (currentMonth/nextArinVisitMonth, previewMonth twice); the day
//     operands are lost -> {(currentMonth,currentDay),(nextArinVisitMonth,
//     nextArinVisitDay)} and {(previewMonth,previewDay),(previewMonth,
//     previewArinDay)}, consistent with CalendarGridUI.UpdateArinMarkers
//     (visit.x = month, visit.y = day).
//   - RunSkip month-change detection: IL compares two loads of
//     PlayerData.currentMonth across AdvanceGameDate; reconstructed as a
//     snapshot before AdvanceGameDate then compare.
//   - BuildUI Background RectTransform anchors/offsets: IL passes the same
//     lost vector local to anchorMin/anchorMax/offsetMin/offsetMax (default
//     Vector2.zero) -> all four set to Vector2.zero.
//   - BuildUI parent RectTransform fallback: lost call @18032B9E0 ->
//     base.gameObject.AddComponent<RectTransform>().
//   - BuildUI CalendarGridUI.Style: field membership and both palette branches
//     come from the surviving `this` field-load order; the paper branch maps
//     paperTextColor/paperDimTextColor/paperSaturdayTextColor/
//     paperSundayTextColor/paperCardColor/paperCellSpacing/
//     paperHighlightCellColor onto the shared theme fields and the paper
//     fields (card/line/band/bandText/sprite/bandOverhang) as well.
//   - BuildUI DateSkipSidePanel.Style: struct stores were lost; font =
//     LanguageManager.GetCurrentFont() (fallback grid font), cardColor/
//     lineColor/bandColor/bandTextColor/textColor reuse the selected calendar
//     theme, lossColor = lossColor, highlightColor = paperHighlightCellColor,
//     buttonColor = buttonColor (all three explicitly loaded in IL),
//     calendarRightEdge = CardWidth*0.5 + horizontalOffset, verticalOffset =
//     verticalOffset (both computed in IL right before the store).
//   - BuildUI SideColumn rect: CreateRect(parent, "SideColumn", position,
//     size) position/size operands are lost -> position (calendarRightEdge,
//     verticalOffset), size Vector2.zero (the SidePanel private constants
//     ColumnWidth/ColumnGap are never materialized as ldc.r4 in BuildUI).
//   - GetPhase calls GraceDays(data) for the inline grace-tier lookup.

namespace Lobby.DateSkip
{
	public class DateSkipController : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CRunSkip_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public DateSkipController _003C_003E4__this;

			private PlayerData _003Cdata_003E5__2;

			private int _003CtargetMonth_003E5__3;

			private int _003CtargetDay_003E5__4;

			private int _003CdecayBeforeSkip_003E5__5;

			private float _003Ct_003E5__6;

			private float _003Ct_003E5__7;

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
			public _003CRunSkip_003Ed__54(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				DateSkipController controller = _003C_003E4__this;
				int num = _003C_003E1__state;
				float num2 = 0f;
				if (num == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__6 = 0f;
				}
				else if (num == 1)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__6 += Time.deltaTime;
				}
				else if (num == 2)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__7 += Time.deltaTime;
					num2 = 0f;
					goto IL_WaitCheck;
				}
				else
				{
					return false;
				}
				if (controller.startDelay > _003Ct_003E5__6 && !controller.skipRequested)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_003Cdata_003E5__2 = DataManager.instance.nowPlayer;
				_003CtargetMonth_003E5__3 = _003Cdata_003E5__2.nextArinVisitMonth;
				_003CtargetDay_003E5__4 = _003Cdata_003E5__2.nextArinVisitDay;
				_003CdecayBeforeSkip_003E5__5 = -1;
				num2 = 0f;
				IL_LoopStep:
				PlayerData playerData = _003Cdata_003E5__2;
				if (controller.skipRequested && _003CdecayBeforeSkip_003E5__5 < 0)
				{
					_003CdecayBeforeSkip_003E5__5 = playerData.visitDecayApplied;
				}
				int monthBefore = playerData.currentMonth;
				DataManager.instance.AdvanceGameDate();
				if (!controller.skipRequested)
				{
					if (playerData.currentMonth != monthBefore)
					{
						controller.calendarGrid.Populate(playerData.currentYear, playerData.currentMonth, playerData.currentDay);
					}
					controller.calendarGrid.HighlightDay(playerData.currentDay);
				}
				bool reached = playerData.currentMonth == _003CtargetMonth_003E5__3 && playerData.currentDay == _003CtargetDay_003E5__4;
				controller.ApplyDecay(playerData, !controller.skipRequested);
				int elapsed = ((playerData.lastMassageDay >= 0) ? (playerData.daysSinceArinArrived - playerData.lastMassageDay) : 0);
				bool thoughtChanged = controller.UpdateThought(elapsed, controller.skipRequested, reached);
				if (!controller.skipRequested)
				{
					int num3 = playerData.currentMonth;
					int num4 = playerData.currentDay;
					int num5 = 0;
					while ((num3 != _003CtargetMonth_003E5__3 || num4 != _003CtargetDay_003E5__4) && num5 < 400)
					{
						num4++;
						if (num4 > GameCalendar.GetDaysInMonth(num3))
						{
							if (num3 == 12)
							{
								num3 = 1;
								num4 = 1;
							}
							else
							{
								num3++;
								num4 = 1;
							}
						}
						num5++;
					}
					controller.sidePanel.SetCountdown(num5);
					float num6 = ((thoughtChanged && !reached) ? controller.thoughtChangePause : 0f);
					_003Ct_003E5__6 = controller.stepDelay + num6;
					_003Ct_003E5__7 = 0f;
					num2 = 0f;
				}
				IL_WaitCheck:
				if (_003Ct_003E5__6 > _003Ct_003E5__7 && !controller.skipRequested)
				{
					_003C_003E2__current = num2;
					_003C_003E1__state = 2;
					return true;
				}
				IL_TargetCheck:
				PlayerData playerData2 = _003Cdata_003E5__2;
				if (playerData2.currentMonth != _003CtargetMonth_003E5__3 || playerData2.currentDay != _003CtargetDay_003E5__4)
				{
					goto IL_LoopStep;
				}
				playerData2.arinVisitCount++;
				DataManager.instance.AutoSave();
				controller.calendarGrid.Populate(playerData2.currentYear, playerData2.currentMonth, playerData2.currentDay);
				controller.calendarGrid.HighlightDay(playerData2.currentDay);
				controller.sidePanel.SetCountdown(0);
				controller.sidePanel.SetAffection(playerData2.affection, playerData2.visitDecayApplied);
				if (_003CdecayBeforeSkip_003E5__5 >= 0 && playerData2.visitDecayApplied > _003CdecayBeforeSkip_003E5__5)
				{
					controller.sidePanel.PopLoss(playerData2.visitDecayApplied - _003CdecayBeforeSkip_003E5__5);
				}
				controller.arrived = true;
				controller.sidePanel.SetArrived(true);
				return false;
			}

			bool IEnumerator.MoveNext()
			{
				return MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				throw new NotSupportedException();
			}
		}

		[Header("Calendar style")]
		[Tooltip("Image placed inside the date cell of Arin's next visit day")]
		[SerializeField]
		private Sprite arinSprite;

		[SerializeField]
		private Color normalTextColor;

		[SerializeField]
		private Color dimTextColor;

		[SerializeField]
		private Color saturdayTextColor;

		[SerializeField]
		private Color sundayTextColor;

		[SerializeField]
		private Color normalCellColor;

		[SerializeField]
		private Color highlightCellColor;

		[SerializeField]
		private Color backgroundColor;

		[SerializeField]
		private Vector2 cellSize;

		[SerializeField]
		private float cellSpacing;

		[Tooltip("Moves the whole calendar up (+) or down (-) from the screen center, in pixels")]
		[SerializeField]
		private float verticalOffset;

		[Tooltip("Moves the calendar left (-) or right (+) to make room for the side panel on the right")]
		[SerializeField]
		private float horizontalOffset;

		[Header("Paper style")]
		[Tooltip("Turn off to go back to the original dark grid style (uses the 'Calendar style' colors above)")]
		[SerializeField]
		private bool usePaperStyle;

		[Tooltip("Optional. Replaces the flat card color with this image at its native pixel size")]
		[SerializeField]
		private Sprite paperCardSprite;

		[Tooltip("Optional. Replaces the flat month band color with this image at its native pixel size")]
		[SerializeField]
		private Sprite paperBandSprite;

		[Tooltip("How many pixels the band image (its rings) sticks out above the card's top edge")]
		[SerializeField]
		private float paperBandOverhang;

		[Tooltip("Card color when no card image is set. Also the fill color of every date cell, so with a card image set it to the image's paper color")]
		[SerializeField]
		private Color paperCardColor;

		[Tooltip("Grid line color — shows through the gaps between cells")]
		[SerializeField]
		private Color paperLineColor;

		[SerializeField]
		private Color paperBandColor;

		[SerializeField]
		private Color paperBandTextColor;

		[SerializeField]
		private Color paperTextColor;

		[SerializeField]
		private Color paperDimTextColor;

		[SerializeField]
		private Color paperSaturdayTextColor;

		[SerializeField]
		private Color paperSundayTextColor;

		[SerializeField]
		private Color paperHighlightCellColor;

		[Tooltip("Gap between cells = grid line thickness")]
		[SerializeField]
		private float paperCellSpacing;

		[Header("Scene refs")]
		[Tooltip("FadeInOut's black overlay image — kept as the topmost sibling so it covers the calendar during fades")]
		[SerializeField]
		private RectTransform blackImageTransform;

		[Tooltip("SaveLoadWindow prefab, spawned when the Save button is first pressed")]
		[SerializeField]
		private SaveLoadPanel saveWindowPrefab;

		[Header("Timing")]
		[Tooltip("Delay before the skip animation starts, in seconds")]
		[SerializeField]
		private float startDelay;

		[Tooltip("Delay between each day step, in seconds")]
		[SerializeField]
		private float stepDelay;

		[Tooltip("Pause after reaching the target day before fading to the lobby, in seconds")]
		[SerializeField]
		private float arrivalPauseDuration;

		[Header("Affection decay by visit gap")]
		[Tooltip("Upper affection bound of each tier (0-20, 21-50, 51-80, 81-100)")]
		[SerializeField]
		private float[] tierMaxAffection;

		[Tooltip("Days without a visit before affection starts dropping, per tier")]
		[SerializeField]
		private int[] tierGraceDays;

		[SerializeField]
		private int decayEveryDays;

		[SerializeField]
		private int decayAmount;

		[Header("Side panel")]
		[SerializeField]
		private Color lossColor;

		[Tooltip("Main button color (Go to Work). Matches the calendar's month band")]
		[SerializeField]
		private Color buttonColor;

		[Tooltip("Extra pause on the day Arin's thought changes, so it can be read")]
		[SerializeField]
		private float thoughtChangePause;

		[Header("Editor preview")]
		[Tooltip("Font used only by Rebuild Calendar Preview — outside Play mode there is no DataManager to supply the language font")]
		[SerializeField]
		private Font previewFont;

		[SerializeField]
		private int previewYear;

		[SerializeField]
		private int previewMonth;

		[SerializeField]
		private int previewDay;

		[Tooltip("Day of the preview month that shows the Arin image")]
		[SerializeField]
		private int previewArinDay;

		private CalendarGridUI calendarGrid;

		private DateSkipSidePanel sidePanel;

		private SaveLoadPanel saveWindow;

		private bool skipRequested;

		private bool arrived;

		private string currentThoughtKey;

		private void Start()
		{
			ClearGeneratedChildren();
			BuildUI();
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			// HYPOTHESIS: day operands of both Vector2Int entries were lost in IL.
			calendarGrid.arinVisits = new Vector2Int[2]
			{
				new Vector2Int(nowPlayer.currentMonth, nowPlayer.currentDay),
				new Vector2Int(nowPlayer.nextArinVisitMonth, nowPlayer.nextArinVisitDay)
			};
			calendarGrid.Populate(nowPlayer.currentYear, nowPlayer.currentMonth, nowPlayer.currentDay);
			int elapsed = ((nowPlayer.lastMassageDay >= 0) ? (nowPlayer.daysSinceArinArrived - nowPlayer.lastMassageDay) : 0);
			sidePanel.OnSkip = delegate
			{
				skipRequested = true;
			};
			sidePanel.OnSave = Save;
			sidePanel.OnWork = GoToWork;
			sidePanel.SetCountdown(DaysUntil(nowPlayer, nowPlayer.nextArinVisitMonth, nowPlayer.nextArinVisitDay));
			sidePanel.SetAffection(nowPlayer.affection, nowPlayer.visitDecayApplied);
			UpdateThought(elapsed, instant: true);
			StartCoroutine(RunSkip());
		}

		[ContextMenu("Rebuild Calendar Preview")]
		private void RebuildPreview()
		{
			ClearGeneratedChildren();
			BuildUI();
			// HYPOTHESIS: day operands of both Vector2Int entries were lost in IL.
			calendarGrid.arinVisits = new Vector2Int[2]
			{
				new Vector2Int(previewMonth, previewDay),
				new Vector2Int(previewMonth, previewArinDay)
			};
			calendarGrid.Populate(previewYear, previewMonth, previewDay);
			sidePanel.SetCountdown(previewArinDay - previewDay);
			sidePanel.SetAffection(52f, 3);
			sidePanel.SetThought("dateskip_f_forget", instant: true);
		}

		private void ClearChildren(Transform parent, Transform keep)
		{
			if (parent == null)
			{
				return;
			}
			for (int i = parent.childCount - 1; i >= 0; i--)
			{
				Transform child = parent.GetChild(i);
				if (child == blackImageTransform || child == keep)
				{
					continue;
				}
				if (Application.isPlaying)
				{
					UnityEngine.Object.Destroy(child.gameObject);
				}
				else
				{
					UnityEngine.Object.DestroyImmediate(child.gameObject);
				}
			}
		}

		private void ClearGeneratedChildren()
		{
			Transform transform = base.transform;
			Transform transform2 = Letterbox16x9.ContentRoot(transform);
			ClearChildren(base.transform, transform2);
			if (transform2 != base.transform)
			{
				ClearChildren(transform2, null);
			}
			CalendarGridUI component = GetComponent<CalendarGridUI>();
			if (component != null)
			{
				if (Application.isPlaying)
				{
					UnityEngine.Object.Destroy(component);
				}
				else
				{
					UnityEngine.Object.DestroyImmediate(component);
				}
			}
			DateSkipSidePanel component2 = GetComponent<DateSkipSidePanel>();
			if (component2 != null)
			{
				if (Application.isPlaying)
				{
					UnityEngine.Object.Destroy(component2);
				}
				else
				{
					UnityEngine.Object.DestroyImmediate(component2);
				}
			}
			calendarGrid = null;
			sidePanel = null;
		}

		private void BuildUI()
		{
			RectTransform rectTransform = base.transform as RectTransform;
			if (rectTransform == null)
			{
				// HYPOTHESIS: lost call @18032B9E0 (AddComponent<RectTransform>).
				rectTransform = base.gameObject.AddComponent<RectTransform>();
			}
			GameObject background = new GameObject("Background", typeof(RectTransform), typeof(Image));
			background.transform.SetParent(rectTransform, worldPositionStays: false);
			RectTransform component = background.GetComponent<RectTransform>();
			// HYPOTHESIS: IL passes the same lost vector local to all four properties (default Vector2.zero).
			Vector2 zero = Vector2.zero;
			component.anchorMin = zero;
			component.anchorMax = zero;
			component.offsetMin = zero;
			component.offsetMax = zero;
			background.GetComponent<Image>().color = backgroundColor;
			calendarGrid = base.gameObject.AddComponent<CalendarGridUI>();
			Font font = ((DataManager.instance != null) ? DataManager.instance.GetCurrentFont() : previewFont);
			CalendarGridUI.Style style = default(CalendarGridUI.Style);
			style.font = font;
			style.arinSprite = arinSprite;
			style.paper = usePaperStyle;
			style.cellSize = cellSize;
			style.verticalOffset = verticalOffset;
			style.horizontalOffset = horizontalOffset;
			if (!usePaperStyle)
			{
				style.normalTextColor = normalTextColor;
				style.dimTextColor = dimTextColor;
				style.saturdayTextColor = saturdayTextColor;
				style.sundayTextColor = sundayTextColor;
				style.normalCellColor = normalCellColor;
				style.cellSpacing = cellSpacing;
				style.highlightCellColor = highlightCellColor;
			}
			else
			{
				style.cardSprite = paperCardSprite;
				style.bandSprite = paperBandSprite;
				style.bandOverhang = paperBandOverhang;
				style.cardColor = paperCardColor;
				style.lineColor = paperLineColor;
				style.bandColor = paperBandColor;
				style.bandTextColor = paperBandTextColor;
				style.normalTextColor = paperTextColor;
				style.dimTextColor = paperDimTextColor;
				style.saturdayTextColor = paperSaturdayTextColor;
				style.sundayTextColor = paperSundayTextColor;
				style.normalCellColor = paperCardColor;
				style.cellSpacing = paperCellSpacing;
				style.highlightCellColor = paperHighlightCellColor;
			}
			calendarGrid.Init(rectTransform, style);
			sidePanel = base.gameObject.AddComponent<DateSkipSidePanel>();
			Font font2 = LanguageManager.GetCurrentFont();
			if (font2 == null)
			{
				font2 = font;
			}
			float num = calendarGrid.CardWidth * 0.5f;
			float num2 = num + horizontalOffset;
			DateSkipSidePanel.Style style2 = default(DateSkipSidePanel.Style);
			style2.font = font2;
			// HYPOTHESIS: panel theme colors reuse the selected calendar palette.
			style2.cardColor = style.cardColor;
			style2.lineColor = style.lineColor;
			style2.bandColor = style.bandColor;
			style2.bandTextColor = style.bandTextColor;
			style2.textColor = style.normalTextColor;
			style2.lossColor = lossColor;
			style2.highlightColor = paperHighlightCellColor;
			style2.buttonColor = buttonColor;
			style2.calendarRightEdge = num2;
			style2.verticalOffset = verticalOffset;
			sidePanel.style = style2;
			// HYPOTHESIS: position/size of SideColumn lost in IL.
			RectTransform column = DateSkipSidePanel.CreateRect(rectTransform, "SideColumn", new Vector2(num2, verticalOffset), Vector2.zero);
			sidePanel.BuildMemo(column, 230f);
			sidePanel.BuildStatus(column, -40f);
			sidePanel.BuildButtons(column, -150f);
			sidePanel.SetArrived(arrived: false);
			if (Application.isPlaying)
			{
				LanguageManager.OnLanguageChanged += sidePanel.HandleLanguageChanged;
			}
			if (blackImageTransform != null)
			{
				blackImageTransform.SetAsLastSibling();
				Canvas canvas = blackImageTransform.GetComponent<Canvas>();
				if (canvas == null)
				{
					canvas = blackImageTransform.gameObject.AddComponent<Canvas>();
				}
				canvas.overrideSorting = true;
				canvas.sortingOrder = 1000;
				if (blackImageTransform.GetComponent<GraphicRaycaster>() == null)
				{
					blackImageTransform.gameObject.AddComponent<GraphicRaycaster>();
				}
			}
		}

		[IteratorStateMachine(typeof(_003CRunSkip_003Ed__54))]
		private IEnumerator RunSkip()
		{
			_003CRunSkip_003Ed__54 obj = new _003CRunSkip_003Ed__54(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		private static int ElapsedDays(PlayerData data)
		{
			if (data.lastMassageDay < 0)
			{
				return 0;
			}
			return data.daysSinceArinArrived - data.lastMassageDay;
		}

		private static int DaysUntil(PlayerData data, int month, int day)
		{
			int num = data.currentMonth;
			int num2 = data.currentDay;
			int num3 = 0;
			while ((num != month || num2 != day) && num3 < 400)
			{
				num2++;
				if (num2 > GameCalendar.GetDaysInMonth(num))
				{
					if (num == 12)
					{
						num = 1;
						num2 = 1;
					}
					else
					{
						num++;
						num2 = 1;
					}
				}
				num3++;
			}
			return num3;
		}

		private int GraceDays(PlayerData data)
		{
			for (int i = 0; i < tierMaxAffection.Length && i < tierGraceDays.Length; i++)
			{
				if (!(tierMaxAffection[i] < data.affectionAtLastMassage))
				{
					return tierGraceDays[i];
				}
			}
			return tierGraceDays[tierGraceDays.Length - 1];
		}

		private void ApplyDecay(PlayerData data, bool animate)
		{
			if (data.lastMassageDay < 0)
			{
				return;
			}
			int num = data.daysSinceArinArrived - data.lastMassageDay;
			int num2 = GraceDays(data);
			int num3 = 0;
			if (num - num2 > 0)
			{
				num3 = ((num - num2) / decayEveryDays) * decayAmount;
			}
			int num4 = num3 - data.visitDecayApplied;
			if (num4 > 0)
			{
				float num5 = Mathf.Max(0f, data.affection - (float)num4);
				data.affection = num5;
				data.visitDecayApplied = num3;
				if (animate)
				{
					sidePanel.SetAffection(num5, num3);
					sidePanel.PopLoss(num4);
				}
			}
		}

		private bool UpdateThought(int elapsed, bool instant, bool arrivedToday = false)
		{
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			string phase = GetPhase(nowPlayer, elapsed, arrivedToday);
			string text = ThoughtKey(nowPlayer, phase);
			if (text == currentThoughtKey)
			{
				return false;
			}
			currentThoughtKey = text;
			sidePanel.SetThought(text, instant);
			return true;
		}

		private static string ThoughtKey(PlayerData data, string phase)
		{
			string text;
			if (data.lastMassageDay < 0)
			{
				text = "b";
			}
			else if (data.lastMassageResult == "rage" || data.lastMassageResult == "F")
			{
				text = "f";
			}
			else
			{
				text = (data.lastMassageResult ?? "").ToLowerInvariant();
			}
			if (text != "s" && text != "a" && text != "b" && text != "c" && text != "f")
			{
				text = "b";
			}
			int num = ((data.lastMassageDay < 0) ? 1 : MassageState.GetAffectionLevel(data.affectionAtLastMassage));
			string[] array;
			if (phase == "forget")
			{
				array = new string[3] { "forget", "middle", "after" };
			}
			else if (phase == "middle")
			{
				array = new string[2] { "middle", "after" };
			}
			else
			{
				array = new string[1] { phase };
			}
			for (int i = 0; i < array.Length; i++)
			{
				string text2 = "dateskip_" + text + "_" + array[i];
				for (int j = num; j >= 1; j--)
				{
					string key = text2 + "_lv" + j;
					if (Has(key))
					{
						return key;
					}
				}
				if (Has(text2))
				{
					return text2;
				}
			}
			return "dateskip_" + text + "_" + phase;
		}

		private static bool Has(string key)
		{
			return LanguageManager.GetText(key) != key;
		}

		private string GetPhase(PlayerData data, int elapsed, bool arrivedToday)
		{
			if (arrivedToday)
			{
				return "arrival";
			}
			if (data.lastMassageDay >= 0 && elapsed > GraceDays(data))
			{
				return "forget";
			}
			if (elapsed > 0)
			{
				int phaseIndex = ((GameCalendar.GetWeekdayIndex(data.currentYear, data.currentMonth, data.currentDay) - elapsed) % 7 + 7) % 7 + elapsed;
				if (phaseIndex >= 7)
				{
					return "middle";
				}
			}
			return "after";
		}

		private static bool WeekChanged(PlayerData data, int elapsed)
		{
			int phaseIndex = ((GameCalendar.GetWeekdayIndex(data.currentYear, data.currentMonth, data.currentDay) - elapsed) % 7 + 7) % 7 + elapsed;
			return phaseIndex >= 7;
		}

		private void Save()
		{
			if (!arrived)
			{
				return;
			}
			if (saveWindow == null)
			{
				saveWindow = UnityEngine.Object.Instantiate(saveWindowPrefab, base.transform);
				saveWindow.Saved += sidePanel.FlashSaved;
				if (blackImageTransform != null)
				{
					blackImageTransform.SetAsLastSibling();
				}
			}
			saveWindow.Open(SaveLoadPanel.Mode.Save);
		}

		private void GoToWork()
		{
			if (arrived)
			{
				sidePanel.skipButton.interactable = false;
				sidePanel.saveButton.interactable = false;
				sidePanel.workButton.interactable = false;
				TimeSlotCard.GoToLobby();
			}
		}

		public DateSkipController()
		{
			// HYPOTHESIS: all Color defaults below were unresolved metadata loads in
			// the lifted .ctor (default(Color)); Unity serializes scene values.
			dimTextColor = default(Color);
			cellSize = new Vector2(80f, 80f);
			sundayTextColor = default(Color);
			saturdayTextColor = default(Color);
			cellSpacing = 8f;
			highlightCellColor = default(Color);
			verticalOffset = -50f;
			normalCellColor = default(Color);
			horizontalOffset = -220f;
			paperCardColor = default(Color);
			usePaperStyle = true;
			backgroundColor = default(Color);
			paperBandOverhang = 15f;
			paperBandColor = default(Color);
			normalTextColor = default(Color);
			paperLineColor = default(Color);
			paperTextColor = default(Color);
			paperCellSpacing = 2f;
			paperSaturdayTextColor = default(Color);
			startDelay = 1.5f;
			paperDimTextColor = default(Color);
			stepDelay = 0.15f;
			paperHighlightCellColor = default(Color);
			arrivalPauseDuration = 1.5f;
			paperBandTextColor = default(Color);
			paperSundayTextColor = default(Color);
			tierMaxAffection = new float[4] { 20f, 50f, 80f, 100f };
			tierGraceDays = new int[4] { 30, 21, 14, 7 };
			lossColor = default(Color);
			decayEveryDays = 3;
			decayAmount = 1;
			thoughtChangePause = 1.4f;
			previewYear = 1;
			previewMonth = 6;
			buttonColor = default(Color);
			previewDay = 15;
			previewArinDay = 20;
		}
	}
}
