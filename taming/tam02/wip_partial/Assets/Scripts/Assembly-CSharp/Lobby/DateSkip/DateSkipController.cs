using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;

namespace Lobby.DateSkip
{
	public class DateSkipController : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CRunSkip_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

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
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_00cb: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_09c4: Expected I4, but got Obj
				//IL_0093: Expected I4, but got I8
				//IL_0052: Expected I4, but got I8
				//IL_007f: Expected F4, but got I4
				//IL_01d1: Expected I4, but got I8
				//IL_01da: Expected F4, but got I4
				//IL_09a6: Expected Obj, but got F4
				//IL_0407: Expected Obj, but got I4
				//IL_03ee: Expected I4, but got F4
				//IL_0450: Expected I4, but got F4
				//IL_04a2: Expected I4, but got F4
				//IL_05ed: Expected F4, but got I4
				//IL_0b98: Expected F4, but got I4
				DateSkipController dateSkipController = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				float num2;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_098e;
						}
						_003C_003E1__state = -1;
						float deltaTime = Time.deltaTime;
						float num = deltaTime + _003Ct_003E5__7;
						_003Ct_003E5__7 = num;
						num2 = 0f;
						goto IL_09ed;
					}
					_003C_003E1__state = -1;
					float deltaTime2 = Time.deltaTime;
					float num3 = deltaTime2 + _003Ct_003E5__6;
					_003Ct_003E5__6 = num3;
				}
				else
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__6 = 0f;
				}
				if ((object)_003C_003E4__this != null)
				{
					if (dateSkipController.startDelay > _003Ct_003E5__6 && !dateSkipController.skipRequested)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						goto IL_0bdf;
					}
					DataManager instance = DataManager.instance;
					if ((object)DataManager.instance != null)
					{
						_003Cdata_003E5__2 = instance.nowPlayer;
						PlayerData playerData = _003Cdata_003E5__2;
						if (_003Cdata_003E5__2 != null)
						{
							_003CtargetMonth_003E5__3 = playerData.nextArinVisitMonth;
							PlayerData playerData2 = _003Cdata_003E5__2;
							if (_003Cdata_003E5__2 != null)
							{
								_003CtargetDay_003E5__4 = playerData2.nextArinVisitDay;
								_003CdecayBeforeSkip_003E5__5 = -1;
								num2 = 0f;
								goto IL_0b9d;
							}
						}
					}
				}
				goto IL_09b6;
				IL_0b9d:
				if ((object)_003C_003E4__this != null)
				{
					if (dateSkipController.skipRequested && _003CdecayBeforeSkip_003E5__5 < 0)
					{
						PlayerData playerData3 = _003Cdata_003E5__2;
						if (_003Cdata_003E5__2 == null)
						{
							goto IL_09b6;
						}
						_003CdecayBeforeSkip_003E5__5 = playerData3.visitDecayApplied;
					}
					PlayerData playerData4 = _003Cdata_003E5__2;
					if (_003Cdata_003E5__2 != null && (object)DataManager.instance != null)
					{
						DataManager.instance.AdvanceGameDate();
						if (dateSkipController.skipRequested)
						{
							goto IL_039a;
						}
						PlayerData playerData5 = _003Cdata_003E5__2;
						if (_003Cdata_003E5__2 != null)
						{
							if (playerData5.currentMonth != playerData4.currentMonth)
							{
								if ((object)dateSkipController.calendarGrid == null)
								{
									goto IL_09b6;
								}
								dateSkipController.calendarGrid.Populate(playerData5.currentYear, playerData5.currentMonth, playerData5.currentDay);
							}
							PlayerData playerData6 = _003Cdata_003E5__2;
							if (_003Cdata_003E5__2 != null && (object)dateSkipController.calendarGrid != null)
							{
								dateSkipController.calendarGrid.HighlightDay(playerData6.currentDay);
								goto IL_039a;
							}
						}
					}
				}
				goto IL_09b6;
				IL_0633:
				PlayerData playerData7 = _003Cdata_003E5__2;
				if (_003Cdata_003E5__2 != null)
				{
					if (playerData7.currentMonth != _003CtargetMonth_003E5__3 || playerData7.currentDay != _003CtargetDay_003E5__4)
					{
						goto IL_0b9d;
					}
					if (_003Cdata_003E5__2 != null)
					{
						int arinVisitCount = playerData7.arinVisitCount + 1;
						playerData7.arinVisitCount = arinVisitCount;
						if ((object)DataManager.instance != null)
						{
							DataManager.instance.AutoSave();
							if ((object)_003C_003E4__this != null)
							{
								PlayerData playerData8 = _003Cdata_003E5__2;
								if (_003Cdata_003E5__2 != null && (object)dateSkipController.calendarGrid != null)
								{
									dateSkipController.calendarGrid.Populate(playerData8.currentYear, playerData8.currentMonth, playerData8.currentDay);
									PlayerData playerData9 = _003Cdata_003E5__2;
									if (_003Cdata_003E5__2 != null && (object)dateSkipController.calendarGrid != null)
									{
										dateSkipController.calendarGrid.HighlightDay(playerData9.currentDay);
										if ((object)dateSkipController.sidePanel != null)
										{
											dateSkipController.sidePanel.SetCountdown(0);
											PlayerData playerData10 = _003Cdata_003E5__2;
											if (_003Cdata_003E5__2 != null && (object)dateSkipController.sidePanel != null)
											{
												dateSkipController.sidePanel.SetAffection(playerData10.affection, playerData10.visitDecayApplied);
												if (_003CdecayBeforeSkip_003E5__5 >= 0)
												{
													PlayerData playerData11 = _003Cdata_003E5__2;
													if (_003Cdata_003E5__2 == null)
													{
														goto IL_09b6;
													}
													if (playerData11.visitDecayApplied > _003CdecayBeforeSkip_003E5__5)
													{
														if ((object)dateSkipController.sidePanel == null)
														{
															goto IL_09b6;
														}
														int amount = playerData11.visitDecayApplied - _003CdecayBeforeSkip_003E5__5;
														dateSkipController.sidePanel.PopLoss(amount);
													}
												}
												dateSkipController.arrived = true;
												if ((object)dateSkipController.sidePanel != null)
												{
													dateSkipController.sidePanel.SetArrived(arrived: true);
													goto IL_098e;
												}
											}
										}
									}
								}
							}
						}
					}
				}
				goto IL_09b6;
				IL_098e:
				return false;
				IL_0bdf:
				return true;
				IL_09ed:
				if (_003Ct_003E5__6 > _003Ct_003E5__7)
				{
					if ((object)_003C_003E4__this == null)
					{
						goto IL_09b6;
					}
					if (!dateSkipController.skipRequested)
					{
						_003C_003E2__current = num2;
						_003C_003E1__state = 2;
						goto IL_0bdf;
					}
				}
				goto IL_0633;
				IL_09b6:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_039a:
				PlayerData playerData12 = _003Cdata_003E5__2;
				if (_003Cdata_003E5__2 != null)
				{
					bool flag2;
					if (playerData12.currentMonth != _003CtargetMonth_003E5__3)
					{
						flag2 = (byte)(int)num2 != 0;
					}
					else
					{
						object obj2 = playerData12.currentDay - _003CtargetDay_003E5__4;
						bool flag3 = obj2 == null;
						flag2 = flag3;
					}
					bool animate = !dateSkipController.skipRequested;
					_003C_003E4__this.ApplyDecay(_003Cdata_003E5__2, animate);
					PlayerData playerData13 = _003Cdata_003E5__2;
					if (_003Cdata_003E5__2 != null)
					{
						int elapsed = ((playerData13.lastMassageDay >= 0) ? (playerData13.daysSinceArinArrived - playerData13.lastMassageDay) : ((int)num2));
						bool flag4 = _003C_003E4__this.UpdateThought(elapsed, dateSkipController.skipRequested, flag2);
						if (dateSkipController.skipRequested)
						{
							goto IL_0633;
						}
						PlayerData playerData14 = _003Cdata_003E5__2;
						if (_003Cdata_003E5__2 != null)
						{
							int num4 = playerData14.currentMonth;
							int num5 = playerData14.currentDay;
							int num6 = (int)num2;
							while ((num4 != _003CtargetMonth_003E5__3 || num5 != _003CtargetDay_003E5__4) && num6 < 400)
							{
								num5++;
								int daysInMonth = GameCalendar.GetDaysInMonth(num4);
								if (num5 > daysInMonth)
								{
									int num7 = num4 + 1;
									bool flag5 = num4 == 12;
									num5 = 1;
									num4 = 1;
									if (!flag5)
									{
										num5 = 1;
										num4 = num7;
									}
								}
								num6++;
							}
							if ((object)dateSkipController.sidePanel != null)
							{
								dateSkipController.sidePanel.SetCountdown(num6);
								float num8 = ((!flag4 || flag2) ? 0f : dateSkipController.thoughtChangePause);
								float num9 = dateSkipController.stepDelay + num8;
								_003Ct_003E5__6 = num9;
								_003Ct_003E5__7 = 0f;
								num2 = 0f;
								goto IL_09ed;
							}
						}
					}
				}
				goto IL_09b6;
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
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			CalendarGridUI calendarGridUI = calendarGrid;
			Vector2Int[] arinVisits = new Vector2Int[2];
			_ = nowPlayer.currentMonth;
			_ = nowPlayer.nextArinVisitMonth;
			calendarGridUI.arinVisits = arinVisits;
			calendarGrid.Populate(nowPlayer.currentYear, nowPlayer.currentMonth, nowPlayer.currentDay);
			int elapsed = ((nowPlayer.lastMassageDay >= 0) ? (nowPlayer.daysSinceArinArrived - nowPlayer.lastMassageDay) : 0);
			DateSkipSidePanel dateSkipSidePanel = sidePanel;
			Action onSkip = () =>
			{
				skipRequested = true;
			};
			dateSkipSidePanel.OnSkip = onSkip;
			DateSkipSidePanel dateSkipSidePanel2 = sidePanel;
			Action onSave = Save;
			dateSkipSidePanel2.OnSave = onSave;
			DateSkipSidePanel dateSkipSidePanel3 = sidePanel;
			Action onWork = GoToWork;
			dateSkipSidePanel3.OnWork = onWork;
			int countdown = DaysUntil(nowPlayer, nowPlayer.nextArinVisitMonth, nowPlayer.nextArinVisitDay);
			sidePanel.SetCountdown(countdown);
			sidePanel.SetAffection(nowPlayer.affection, nowPlayer.visitDecayApplied);
			bool flag = UpdateThought(elapsed, instant: true);
			_003CRunSkip_003Ed__54 obj = new _003CRunSkip_003Ed__54(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[ContextMenu("Rebuild Calendar Preview")]
		private void RebuildPreview()
		{
			ClearGeneratedChildren();
			BuildUI();
			CalendarGridUI calendarGridUI = calendarGrid;
			Vector2Int[] arinVisits = new Vector2Int[2];
			_ = previewMonth;
			_ = previewMonth;
			calendarGridUI.arinVisits = arinVisits;
			calendarGrid.Populate(previewYear, previewMonth, previewDay);
			int countdown = previewArinDay - previewDay;
			sidePanel.SetCountdown(countdown);
			sidePanel.SetAffection(52f, 3);
			sidePanel.SetThought("dateskip_f_forget", instant: true);
		}

		private void ClearChildren(Transform parent, Transform keep)
		{
			//IL_0155: Expected Obj, but got I4
			//IL_0112: Expected I, but got Obj
			//IL_00cd: Expected I, but got Obj
			bool flag = (nint)parent < 0;
			int childCount = parent.childCount;
			int num = childCount - 1;
			if (flag)
			{
				return;
			}
			object obj3;
			do
			{
				Transform child = parent.GetChild(num);
				bool flag2 = child == blackImageTransform;
				bool flag3 = (flag2 ? 1 : 0) < (false ? 1 : 0);
				if (!flag2)
				{
					bool flag4 = child == keep;
					flag3 = (flag4 ? 1 : 0) < (false ? 1 : 0);
					if (!flag4)
					{
						if (!Application.isPlaying)
						{
							GameObject obj = child.gameObject;
							nint num2 = (nint)typeof(UnityEngine.Object);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v291 @ rcx_v16 (Il2CppClass<UnityEngine.Object>)+E4]");
							flag3 = (nint)0 < (nint)0;
							UnityEngine.Object.DestroyImmediate(obj);
						}
						else
						{
							GameObject obj2 = child.gameObject;
							nint num3 = (nint)typeof(UnityEngine.Object);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v292 @ rcx_v14 (Il2CppClass<UnityEngine.Object>)+E4]");
							flag3 = (nint)0 < (nint)0;
							UnityEngine.Object.Destroy(obj2);
						}
					}
				}
				num--;
				obj3 = !flag3;
			}
			while (obj3 != null);
		}

		private void ClearGeneratedChildren()
		{
			Transform canvasRoot = base.transform;
			Transform transform = Letterbox16x9.ContentRoot(canvasRoot);
			Transform parent = base.transform;
			ClearChildren(parent, transform);
			Transform transform2 = base.transform;
			if (transform != transform2)
			{
				ClearChildren(transform, null);
			}
			CalendarGridUI component = GetComponent<CalendarGridUI>();
			if (component != null)
			{
				if (!Application.isPlaying)
				{
					UnityEngine.Object.DestroyImmediate(component);
				}
				else
				{
					UnityEngine.Object.Destroy(component);
				}
			}
			DateSkipSidePanel component2 = GetComponent<DateSkipSidePanel>();
			if (component2 != null)
			{
				if (!Application.isPlaying)
				{
					UnityEngine.Object.DestroyImmediate(component2);
				}
				else
				{
					UnityEngine.Object.Destroy(component2);
				}
			}
			calendarGrid = null;
			sidePanel = null;
		}

		private unsafe void BuildUI()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_006b: Expected VT, but got Obj
			//IL_00f9: Expected VT, but got Obj
			//IL_06fb: Expected I, but got Obj
			//IL_0099: Expected I, but got Obj
			//IL_0127: Expected I, but got Obj
			//IL_0137: Expected Obj, but got I
			//IL_07d1: Expected I, but got Obj
			//IL_01ea: Expected I, but got Obj
			//IL_01f8: Expected VT, but got Ref
			//IL_0245: Expected Obj, but got Ref
			//IL_081f: Expected Obj, but got Ref
			//IL_0828: Unknown result type (might be due to invalid IL or missing references)
			//IL_082d: Expected Obj, but got Unknown
			//IL_0842: Expected Obj, but got Ref
			//IL_0852: Unknown result type (might be due to invalid IL or missing references)
			//IL_0857: Expected Obj, but got Unknown
			//IL_032a: Expected Obj, but got VT
			//IL_02bb: Expected Obj, but got VT
			//IL_0359: Expected Obj, but got Ref
			//IL_0367: Expected Obj, but got Ref
			//IL_0370: Unknown result type (might be due to invalid IL or missing references)
			//IL_0375: Expected Obj, but got Unknown
			//IL_038b: Expected VT, but got Ref
			//IL_03e2: Unknown result type (might be due to invalid IL or missing references)
			//IL_03e7: Expected Obj, but got Unknown
			object obj2 = default;
			object obj = (object)(&obj2);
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
					goto IL_0758;
				}
			}
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v608 @ rdx_v73 (Il2CppClass<System.Type[]>)+40]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				Transform transform3 = (Transform)(object)typeFromHandle;
				if (flag3)
				{
					goto IL_0758;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v788 @ rdx_v71 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				Type type = typeFromHandle2;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj6 = default;
					throw obj6;
				}
			}
			array[1] = typeFromHandle2;
			GameObject gameObject = new GameObject("Background", array);
			Transform transform4 = gameObject.transform;
			transform4.SetParent(transform2, worldPositionStays: false);
			RectTransform component = gameObject.GetComponent<RectTransform>();
			Vector2 vector = default;
			component.anchorMin = vector;
			component.anchorMax = vector;
			component.offsetMin = vector;
			nint num4 = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v916 @ rax_v35 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num5 = 0;
			component.offsetMax = vector;
			Image component2 = gameObject.GetComponent<Image>();
			nint num6 = (nint)component2;
			Color color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 64));
			_ = backgroundColor;
			component2.color = color;
			GameObject gameObject2 = base.gameObject;
			CalendarGridUI calendarGridUI = gameObject2.AddComponent<CalendarGridUI>();
			calendarGrid = calendarGridUI;
			object obj7 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 184));
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803DBEC0");
			if (DataManager.instance != null)
			{
				Font currentFont = DataManager.instance.GetCurrentFont();
			}
			else
			{
				Font currentFont = previewFont;
			}
			_ = arinSprite;
			object obj8 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 48));
			object obj9 = obj8 + 128;
			_ = usePaperStyle;
			object obj10 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 176));
			_ = cellSize;
			object obj11 = obj10 + 128;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (Lobby.DateSkip.DateSkipController)+9C]");
			_ = 0;
			_ = verticalOffset;
			_ = horizontalOffset;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53-80]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53-70]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53-60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53-50]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53-40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53-30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53-20]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53-10]");
			_ = 0;
			obj9 = obj11;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53+10]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53+20]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53+30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53+40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1031 @ rax_v53+50]");
			_ = 0;
			if (!usePaperStyle)
			{
				_ = normalTextColor;
				_ = dimTextColor;
				obj = saturdayTextColor;
				_ = sundayTextColor;
				_ = normalCellColor;
				_ = cellSpacing;
				_ = highlightCellColor;
			}
			else
			{
				_ = paperCardSprite;
				_ = paperBandSprite;
				_ = paperBandOverhang;
				_ = paperCardColor;
				_ = paperLineColor;
				_ = paperBandColor;
				_ = paperBandTextColor;
				_ = paperTextColor;
				_ = paperDimTextColor;
				obj = paperSaturdayTextColor;
				_ = paperSundayTextColor;
				_ = paperCardColor;
				_ = paperCellSpacing;
				_ = paperHighlightCellColor;
			}
			object obj12 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 48));
			object obj13 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 400));
			object obj14 = obj12 + 128;
			obj13 = obj12;
			CalendarGridUI.Style calendarStyle = (CalendarGridUI.Style)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 400));
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1063 @ rax_v55+10]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56-60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56-50]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56-40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56-30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56-20]");
			_ = 0;
			object obj15 = obj13 + 128;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56-10]");
			_ = 0;
			obj15 = obj14;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56+10]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56+20]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56+30]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56+40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rax_v56+50]");
			_ = 0;
			calendarGrid.Init((RectTransform)transform2, calendarStyle);
			GameObject gameObject3 = base.gameObject;
			DateSkipSidePanel dateSkipSidePanel = gameObject3.AddComponent<DateSkipSidePanel>();
			sidePanel = dateSkipSidePanel;
			DateSkipSidePanel dateSkipSidePanel2 = sidePanel;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			Font currentFont2 = LanguageManager.GetCurrentFont();
			if (currentFont2 != null)
			{
				Font currentFont3 = LanguageManager.GetCurrentFont();
			}
			CalendarGridUI calendarGridUI2 = calendarGrid;
			_ = lossColor;
			_ = paperHighlightCellColor;
			_ = buttonColor;
			float num7 = calendarGridUI2.CardWidth * 0.5f;
			float num8 = num7 + horizontalOffset;
			_ = verticalOffset;
			DateSkipSidePanel.Style style = default;
			dateSkipSidePanel2.style = style;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-80]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-70]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-60]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-50]");
			_ = 0;
			RectTransform column = DateSkipSidePanel.CreateRect(transform2, "SideColumn", vector, vector);
			dateSkipSidePanel2.BuildMemo(column, 230f);
			dateSkipSidePanel2.BuildStatus(column, -40f);
			dateSkipSidePanel2.BuildButtons(column, -150f);
			dateSkipSidePanel2.SetArrived(arrived: false);
			if (Application.isPlaying)
			{
				Action value = dateSkipSidePanel2.HandleLanguageChanged;
				LanguageManager.OnLanguageChanged += value;
			}
			if (blackImageTransform != null)
			{
				blackImageTransform.SetAsLastSibling();
				Canvas component3 = blackImageTransform.GetComponent<Canvas>();
				bool flag5 = component3 == null;
				bool flag6 = !flag5;
				Canvas canvas = component3;
				if (!flag6)
				{
					GameObject gameObject4 = blackImageTransform.gameObject;
					Canvas canvas2 = gameObject4.AddComponent<Canvas>();
					canvas = canvas2;
				}
				canvas.overrideSorting = true;
				canvas.sortingOrder = 1000;
				GraphicRaycaster component4 = blackImageTransform.GetComponent<GraphicRaycaster>();
				if (component4 == null)
				{
					GameObject gameObject5 = blackImageTransform.gameObject;
					GraphicRaycaster graphicRaycaster = gameObject5.AddComponent<GraphicRaycaster>();
				}
			}
			return;
			IL_0758:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
			Type type2 = default;
			throw type2;
		}

		[IteratorStateMachine(typeof(_003CRunSkip_003Ed__54))]
		private IEnumerator RunSkip()
		{
			_003CRunSkip_003Ed__54 obj = new _003CRunSkip_003Ed__54(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private static int ElapsedDays(PlayerData data)
		{
			//IL_0072: Expected I4, but got Obj
			if (data != null)
			{
				if (data.lastMassageDay < 0)
				{
					return 0;
				}
				return data.daysSinceArinArrived - data.lastMassageDay;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		private static int DaysUntil(PlayerData data, int month, int day)
		{
			//IL_010e: Expected I4, but got Obj
			if (data != null)
			{
				int num = data.currentMonth;
				int num2 = data.currentDay;
				int num3 = 0;
				while ((num != month || num2 != day) && num3 < 400)
				{
					num2++;
					int daysInMonth = GameCalendar.GetDaysInMonth(num);
					if (num2 > daysInMonth)
					{
						int num4 = num + 1;
						bool flag = num == 12;
						num = 1;
						num2 = 1;
						if (!flag)
						{
							num = num4;
							num2 = 1;
						}
					}
					num3++;
				}
				return num3;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		private int GraceDays(PlayerData data)
		{
			//IL_0018: Expected Obj, but got I4
			//IL_0021: Expected Obj, but got I4
			//IL_0116: Expected Obj, but got I4
			//IL_0152: Expected I4, but got Obj
			//IL_00ad: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b2: Expected Obj, but got Unknown
			float[] array = tierMaxAffection;
			object obj = 0;
			object obj2 = 0;
			int[] array3;
			object obj3;
			while (true)
			{
				if ((nint)obj < array.Length)
				{
					int[] array2 = tierGraceDays;
					if ((nint)obj2 < array2.Length)
					{
						if ((nint)obj2 < array.Length)
						{
							if (array[obj2] < data.affectionAtLastMassage)
							{
								obj2++;
								obj = obj2;
								continue;
							}
							array3 = tierGraceDays;
							if ((nint)obj2 < array3.Length)
							{
								obj3 = obj2;
								break;
							}
						}
						goto IL_0144;
					}
				}
				int[] array4 = tierGraceDays;
				obj3 = array4.Length - 1;
				if ((nint)obj3 < array4.Length)
				{
					array3 = array4;
					break;
				}
				goto IL_0144;
				IL_0144:
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (int)ex;
			}
			return array3[obj3];
		}

		private void ApplyDecay(PlayerData data, bool animate)
		{
			//IL_0039: Expected Obj, but got I4
			//IL_011b: Expected Obj, but got I4
			//IL_01f7: Unknown result type (might be due to invalid IL or missing references)
			//IL_01fc: Expected Obj, but got Unknown
			//IL_0140: Unknown result type (might be due to invalid IL or missing references)
			//IL_0145: Expected I4, but got Unknown
			//IL_0186: Expected F4, but got I4
			if (data.lastMassageDay < 0)
			{
				return;
			}
			object obj = data.daysSinceArinArrived - data.lastMassageDay;
			float[] array = tierMaxAffection;
			int num = 0;
			int num2 = 0;
			int num3;
			while (true)
			{
				if (num < array.Length)
				{
					int[] array2 = tierGraceDays;
					if (num2 < array2.Length)
					{
						if (array[num2] < data.affectionAtLastMassage)
						{
							num2++;
							num = num2;
							continue;
						}
						int[] array3 = tierGraceDays;
						num3 = array3[num2];
						break;
					}
				}
				int[] array4 = tierGraceDays;
				object obj2 = array4.Length - 1;
				num3 = array4[obj2];
				break;
			}
			object obj3 = obj - num3;
			bool flag = (nint)obj3 <= 0;
			int num4 = 0;
			if (!flag)
			{
				int num5 = obj3 / decayEveryDays;
				num4 = num5 * decayAmount;
			}
			int num6 = num4 - data.visitDecayApplied;
			if (num6 > 0)
			{
				float num7 = data.affection - (float)num6;
				bool flag2 = 0f > num7;
				float affection = 0f;
				if (!flag2)
				{
					affection = num7;
				}
				data.affection = affection;
				data.visitDecayApplied = num4;
				if (animate)
				{
					sidePanel.SetAffection(affection, num4);
					sidePanel.PopLoss(num6);
				}
			}
		}

		private bool UpdateThought(int elapsed, bool instant, bool arrivedToday = false)
		{
			//IL_00c2: Expected I4, but got Obj
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				string phase = GetPhase(instance.nowPlayer, elapsed, arrivedToday);
				string text = ThoughtKey(instance.nowPlayer, phase);
				if (!(text != currentThoughtKey))
				{
					return false;
				}
				currentThoughtKey = text;
				if ((object)sidePanel != null)
				{
					sidePanel.SetThought(text, instant);
					return true;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private static string ThoughtKey(PlayerData data, string phase)
		{
			//IL_05b5: Expected Obj, but got I4
			//IL_05be: Expected Obj, but got I4
			//IL_03fc: Expected Obj, but got I
			//IL_041b: Expected Obj, but got I
			//IL_04c2: Unknown result type (might be due to invalid IL or missing references)
			//IL_04c7: Expected Obj, but got Unknown
			string text;
			if (data.lastMassageDay < 0)
			{
				text = "b";
			}
			else
			{
				string text2 = data.lastMassageResult;
				if (data.lastMassageResult != "rage" && data.lastMassageResult != "F")
				{
					if (data.lastMassageResult == null)
					{
						text2 = "";
					}
					string text3 = text2.ToLowerInvariant();
					text = text3;
				}
				else
				{
					text = "f";
				}
			}
			if (text != "s" && text != "a" && text != "b" && text != "c" && text != "f")
			{
				text = "b";
			}
			int num;
			if (data.lastMassageDay < 0)
			{
				num = 1;
			}
			else
			{
				int affectionLevel = MassageState.GetAffectionLevel(data.affectionAtLastMassage);
				num = affectionLevel;
			}
			if (phase == "forget")
			{
				string[] array = new string[3];
				if (array.Length > 0)
				{
					array[0] = "forget";
					if (array.Length > 1)
					{
						array[1] = "middle";
						if (array.Length > 2)
						{
							array[2] = "after";
							object obj = array;
							goto IL_05ac;
						}
					}
				}
			}
			else if (phase == "middle")
			{
				string[] array2 = new string[2];
				if (array2.Length > 0)
				{
					array2[0] = "middle";
					if (array2.Length > 1)
					{
						array2[1] = "after";
						object obj = array2;
						goto IL_05ac;
					}
				}
			}
			else
			{
				string[] array3 = new string[1];
				if (array3.Length > 0)
				{
					array3[0] = phase;
					object obj = array3;
					goto IL_05ac;
				}
			}
			goto IL_059e;
			IL_05ac:
			object obj2 = 0;
			object obj3 = 0;
			object obj7 = default;
			object arg = default;
			while (true)
			{
				object obj4 = obj3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v275 @ rdi_v4+18]");
				string text6;
				if ((nint)obj4 < 0)
				{
					object obj5 = obj2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v275 @ rdi_v4+18]");
					if ((nint)obj5 >= 0)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v275 @ rdi_v4+20+v232 @ rsi_v3*8]");
					string text4 = (string)0;
					string text5 = text;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v275 @ rdi_v4+20+v232 @ rsi_v3*8]");
					text6 = "dateskip_" + text5 + "_" + (string)0;
					bool flag = num < 1;
					object obj6 = "_";
					if (flag)
					{
						goto IL_049e;
					}
					while (true)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						string key = $"{text6}_lv{obj7}";
						if (Has(key))
						{
							break;
						}
						int num2 = num - 1;
						bool flag2 = num2 >= 1;
						int num3 = num;
						num3 = num;
						text4 = null;
						obj6 = obj7;
						if (flag2)
						{
							continue;
						}
						goto IL_049e;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					text6 = $"{text6}_lv{arg}";
				}
				else
				{
					text6 = "dateskip_" + text + "_" + phase;
				}
				goto IL_04f9;
				IL_04f9:
				return text6;
				IL_049e:
				if (!Has(text6))
				{
					obj2++;
					obj3 = obj2;
					continue;
				}
				goto IL_04f9;
			}
			goto IL_059e;
			IL_059e:
			return (string)(object)new IndexOutOfRangeException();
		}

		private static bool Has(string key)
		{
			string text = LanguageManager.GetText(key);
			return text != key;
		}

		private string GetPhase(PlayerData data, int elapsed, bool arrivedToday)
		{
			//IL_00ae: Expected Obj, but got I4
			//IL_00b7: Expected Obj, but got I4
			//IL_022b: Expected Obj, but got I4
			//IL_0242: Unknown result type (might be due to invalid IL or missing references)
			//IL_0247: Expected Obj, but got Unknown
			//IL_0279: Unknown result type (might be due to invalid IL or missing references)
			//IL_027e: Expected Obj, but got Unknown
			//IL_0287: Unknown result type (might be due to invalid IL or missing references)
			//IL_028c: Expected Obj, but got Unknown
			//IL_02e2: Unknown result type (might be due to invalid IL or missing references)
			//IL_02e7: Expected Obj, but got Unknown
			//IL_02fc: Unknown result type (might be due to invalid IL or missing references)
			//IL_0301: Expected Obj, but got Unknown
			//IL_01ac: Expected Obj, but got I4
			//IL_013c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0141: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6BC7]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (!arrivedToday)
			{
				if (data != null)
				{
					if (data.lastMassageDay < 0)
					{
						goto IL_01d5;
					}
					float[] array = tierMaxAffection;
					if (tierMaxAffection != null)
					{
						float[] array2 = tierMaxAffection;
						object obj = 0;
						object obj2 = 0;
						while (true)
						{
							int num;
							if ((nint)obj < array.Length)
							{
								int[] array3 = tierGraceDays;
								if (tierGraceDays == null)
								{
									break;
								}
								if ((nint)obj2 < array3.Length)
								{
									if (array2[obj2] < data.affectionAtLastMassage)
									{
										obj2++;
										obj = obj2;
										continue;
									}
									int[] array4 = tierGraceDays;
									num = array4[obj2];
									goto IL_0385;
								}
							}
							int[] array5 = tierGraceDays;
							if (tierGraceDays == null)
							{
								break;
							}
							object obj3 = array5.Length - 1;
							num = array5[obj3];
							goto IL_0385;
							IL_0385:
							if (elapsed > num)
							{
								return "forget";
							}
							goto IL_01d5;
						}
					}
				}
				return (string)(object)new NullReferenceException();
			}
			return "arrival";
			IL_01d5:
			if (elapsed > 0)
			{
				int weekdayIndex = GameCalendar.GetWeekdayIndex(data.currentYear, data.currentMonth, data.currentDay);
				object obj4 = weekdayIndex - elapsed;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
				object obj5 = data.currentMonth + obj4;
				object obj6 = obj5 >> 2;
				object obj7 = obj6 >> 31;
				object obj8 = obj6 + obj7;
				object obj9 = 1 - obj8;
				object obj10 = obj9 * 7;
				object obj11 = obj4 + obj10;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
				object obj12 = obj8 + obj11;
				object obj13 = obj12 >> 2;
				object obj14 = obj13 >> 31;
				object obj15 = obj13 + obj14;
				object obj16 = obj15 * 7;
				object obj17 = obj11 - obj16;
				object obj18 = obj17 + elapsed;
				if ((nint)obj18 >= 7)
				{
					return "middle";
				}
			}
			return "after";
		}

		private static bool WeekChanged(PlayerData data, int elapsed)
		{
			//IL_0186: Expected I4, but got Obj
			//IL_003b: Expected Obj, but got I4
			//IL_0052: Unknown result type (might be due to invalid IL or missing references)
			//IL_0057: Expected Obj, but got Unknown
			//IL_0089: Unknown result type (might be due to invalid IL or missing references)
			//IL_008e: Expected Obj, but got Unknown
			//IL_0097: Unknown result type (might be due to invalid IL or missing references)
			//IL_009c: Expected Obj, but got Unknown
			//IL_00f2: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f7: Expected Obj, but got Unknown
			//IL_010c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0111: Expected Obj, but got Unknown
			//IL_011a: Unknown result type (might be due to invalid IL or missing references)
			//IL_011f: Expected Obj, but got Unknown
			//IL_0128: Unknown result type (might be due to invalid IL or missing references)
			//IL_012d: Expected Obj, but got Unknown
			if (data != null)
			{
				int weekdayIndex = GameCalendar.GetWeekdayIndex(data.currentYear, data.currentMonth, data.currentDay);
				object obj = weekdayIndex - elapsed;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
				object obj2 = data.currentMonth + obj;
				object obj3 = obj2 >> 2;
				object obj4 = obj3 >> 31;
				object obj5 = obj3 + obj4;
				object obj6 = 1 - obj5;
				object obj7 = obj6 * 7;
				object obj8 = obj + obj7;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
				object obj9 = obj5 + obj8;
				object obj10 = obj9 >> 2;
				object obj11 = obj10 >> 31;
				object obj12 = obj10 + obj11;
				object obj13 = obj12 * 7;
				object obj14 = obj8 - obj13;
				object obj15 = obj14 + elapsed;
				object obj16 = obj15 - 7;
				object obj17 = obj15 ^ 7;
				object obj18 = obj15 ^ obj16;
				object obj19 = obj17 & obj18;
				bool flag = (nint)obj19 < 0;
				bool flag2 = (nint)obj16 < 0;
				return flag2 == flag;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private void Save()
		{
			if (!arrived)
			{
				return;
			}
			if (saveWindow == null)
			{
				Transform parent = transform;
				SaveLoadPanel saveLoadPanel = UnityEngine.Object.Instantiate(saveWindowPrefab, parent);
				saveWindow = saveLoadPanel;
				Action value = sidePanel.FlashSaved;
				saveWindow.Saved += value;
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
				DateSkipSidePanel dateSkipSidePanel = sidePanel;
				dateSkipSidePanel.skipButton.interactable = false;
				dateSkipSidePanel.saveButton.interactable = false;
				dateSkipSidePanel.workButton.interactable = false;
				TimeSlotCard.GoToLobby();
			}
		}

		public DateSkipController()
		{
			//IL_00b7: Expected VT, but got I
			//IL_00c2: Expected VT, but got I4
			//IL_00d4: Expected VT, but got I
			//IL_00ec: Expected VT, but got I
			//IL_0109: Expected VT, but got I
			//IL_0126: Expected VT, but got I
			//IL_0143: Expected VT, but got I
			//IL_0160: Expected VT, but got I
			//IL_017d: Expected VT, but got I
			//IL_018f: Expected VT, but got I
			//IL_01a1: Expected VT, but got I
			//IL_01b3: Expected VT, but got I
			//IL_01d0: Expected VT, but got I
			//IL_01ed: Expected VT, but got I
			//IL_020a: Expected VT, but got I
			//IL_0227: Expected VT, but got I
			//IL_0239: Expected VT, but got I
			//IL_0042: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45020]");
			dimTextColor = (Color)0;
			cellSize = (Vector2)1120403456;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F450C0]");
			sundayTextColor = (Color)0;
			_ = 1120403456;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45100]");
			saturdayTextColor = (Color)0;
			cellSpacing = 8f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45070]");
			highlightCellColor = (Color)0;
			verticalOffset = -50f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45000]");
			normalCellColor = (Color)0;
			horizontalOffset = -220f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F450F0]");
			paperCardColor = (Color)0;
			usePaperStyle = true;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45050]");
			backgroundColor = (Color)0;
			paperBandOverhang = 15f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45090]");
			paperBandColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
			normalTextColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F450D0]");
			paperLineColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45060]");
			paperTextColor = (Color)0;
			paperCellSpacing = 2f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F450E0]");
			paperSaturdayTextColor = (Color)0;
			startDelay = 1.5f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45010]");
			paperDimTextColor = (Color)0;
			stepDelay = 0.15f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F450B0]");
			paperHighlightCellColor = (Color)0;
			arrivalPauseDuration = 1.5f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
			paperBandTextColor = (Color)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45080]");
			paperSundayTextColor = (Color)0;
			tierMaxAffection = new float[4] { 20f, 50f, 80f, 100f };
			tierGraceDays = new int[4] { 30, 21, 14, 7 };
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F450A0]");
			lossColor = (Color)0;
			decayEveryDays = 3;
			decayAmount = 1;
			thoughtChangePause = 1.4f;
			previewYear = 1;
			previewMonth = 6;
			Color color = default;
			buttonColor = color;
			previewDay = 15;
			previewArinDay = 20;
		}
	}
}
