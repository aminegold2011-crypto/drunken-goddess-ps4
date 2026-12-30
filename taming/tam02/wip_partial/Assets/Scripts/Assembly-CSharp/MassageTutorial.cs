using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

public class MassageTutorial : MonoBehaviour
{
	private class TipDef
	{
		public string key;

		public Func<List<RectTransform>> rects;
	}

	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Predicate<string> _003C_003E9__79_0;

		public static Predicate<string> _003C_003E9__80_0;

		public static Func<List<RectTransform>> _003C_003E9__81_11;

		public static Func<List<RectTransform>> _003C_003E9__98_0;

		public static Func<List<RectTransform>> _003C_003E9__99_0;

		public static Func<string, bool> _003C_003E9__113_0;

		public static Func<string, bool> _003C_003E9__114_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal bool _003CStart_003Eb__79_0(string k)
		{
			//IL_0058: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A72C2]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (k != null)
			{
				return k.StartsWith("massage_");
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal bool _003CReplay_003Eb__80_0(string k)
		{
			//IL_0058: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A72C3]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (k != null)
			{
				return k.StartsWith("massage_");
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal List<RectTransform> _003CGuideRoutine_003Eb__81_11()
		{
			List<RectTransform> list = new List<RectTransform>();
			RectTransform visibleMemo = ArinRequest.Instance.VisibleMemo;
			int version = list._version + 1;
			list._version = version;
			RectTransform[] items = list._items;
			if (list._size >= items.Length)
			{
				((List<object>)(object)list).AddWithResize((object)visibleMemo);
				return list;
			}
			int size = list._size + 1;
			list._size = size;
			if (list._size < items.Length)
			{
				int num = default;
				items[num] = visibleMemo;
				return list;
			}
			return (List<RectTransform>)(object)new IndexOutOfRangeException();
		}

		internal List<RectTransform> _003CArousalRects_003Eb__98_0()
		{
			if (!(MassageGaugeUI.Instance != null))
			{
				return new List<RectTransform>();
			}
			MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
			List<RectTransform> list;
			if ((object)MassageGaugeUI.Instance != null)
			{
				list = new List<RectTransform>();
				if (!(massageGaugeUI.arousalGauge != null))
				{
					goto IL_0124;
				}
				if ((object)massageGaugeUI.arousalGauge != null)
				{
					Transform transform = massageGaugeUI.arousalGauge.transform;
					if (list != null)
					{
						bool flag = (object)transform == null;
						RectTransform rectTransform = null;
						if (!flag)
						{
							bool flag2 = (object)transform.GetType() != typeof(RectTransform);
							rectTransform = null;
							if (!flag2)
							{
								rectTransform = (RectTransform)transform;
							}
							if ((object)rectTransform == null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								goto IL_0188;
							}
						}
						list.Add(rectTransform);
						goto IL_0124;
					}
				}
			}
			goto IL_0188;
			IL_0188:
			return (List<RectTransform>)(object)new NullReferenceException();
			IL_0124:
			return list;
		}

		internal List<RectTransform> _003CBondRects_003Eb__99_0()
		{
			if (!(MassageGaugeUI.Instance != null))
			{
				return new List<RectTransform>();
			}
			MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
			List<RectTransform> list;
			if ((object)MassageGaugeUI.Instance != null)
			{
				list = new List<RectTransform>();
				if (!(massageGaugeUI.affectionLevelText != null))
				{
					goto IL_00cb;
				}
				if ((object)massageGaugeUI.affectionLevelText != null)
				{
					RectTransform rectTransform = massageGaugeUI.affectionLevelText.rectTransform;
					if (list != null)
					{
						list.Add(rectTransform);
						goto IL_00cb;
					}
				}
			}
			goto IL_0173;
			IL_0173:
			return (List<RectTransform>)(object)new NullReferenceException();
			IL_00cb:
			if (!(massageGaugeUI.rageText != null))
			{
				goto IL_015a;
			}
			if ((object)massageGaugeUI.rageText != null)
			{
				RectTransform rectTransform2 = massageGaugeUI.rageText.rectTransform;
				if (list != null)
				{
					list.Add(rectTransform2);
					goto IL_015a;
				}
			}
			goto IL_0173;
			IL_015a:
			return list;
		}

		internal bool _003CPainRects_003Eb__113_0(string p)
		{
			//IL_0051: Expected I4, but got Obj
			bool flag = PartCondition.Instance != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)PartCondition.Instance != null)
			{
				return PartCondition.Instance.IsInPain(p);
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal bool _003CStiffRects_003Eb__114_0(string p)
		{
			//IL_0051: Expected I4, but got Obj
			bool flag = PartCondition.Instance != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)PartCondition.Instance != null)
			{
				return PartCondition.Instance.IsStiff(p);
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass81_0
	{
		public MassageTutorial _003C_003E4__this;

		public string firstPart;

		public ActionListPanel list;

		public ActionOrderManager order;

		public string secondPart;

		public Func<string, bool> _003C_003E9__13;

		public Func<List<RectTransform>> _003C_003E9__12;

		public Predicate<string> _003C_003E9__14;

		public Func<string, bool> _003C_003E9__16;

		public Func<List<RectTransform>> _003C_003E9__15;

		public Func<string, bool> _003C_003E9__18;

		public Func<List<RectTransform>> _003C_003E9__17;

		internal List<RectTransform> _003CGuideRoutine_003Eb__10()
		{
			MassageTutorial massageTutorial = _003C_003E4__this;
			if ((object)_003C_003E4__this != null)
			{
				Func<List<RectTransform>> auto = _003C_003Ec._003C_003E9__81_11;
				if (_003C_003Ec._003C_003E9__81_11 == null)
				{
					auto = (_003C_003Ec._003C_003E9__81_11 = () =>
					{
						List<RectTransform> list = new List<RectTransform>();
						RectTransform visibleMemo = ArinRequest.Instance.VisibleMemo;
						int version = list._version + 1;
						list._version = version;
						RectTransform[] items = list._items;
						if (list._size >= items.Length)
						{
							((List<object>)(object)list).AddWithResize((object)visibleMemo);
							return list;
						}
						int size = list._size + 1;
						list._size = size;
						if (list._size < items.Length)
						{
							int num = default;
							items[num] = visibleMemo;
							return list;
						}
						return (List<RectTransform>)(object)new IndexOutOfRangeException();
					});
				}
				return Area(massageTutorial.orderArea, auto);
			}
			return (List<RectTransform>)(object)new NullReferenceException();
		}

		internal List<RectTransform> _003CGuideRoutine_003Eb__0()
		{
			MassageTutorial massageTutorial = _003C_003E4__this;
			if ((object)_003C_003E4__this != null)
			{
				Func<List<RectTransform>> auto = _003C_003E9__12;
				if (_003C_003E9__12 == null)
				{
					auto = (_003C_003E9__12 = () =>
					{
						Func<string, bool> match = _003C_003E9__13;
						if (_003C_003E9__13 == null)
						{
							match = (_003C_003E9__13 = (string p) => p == firstPart);
						}
						return PartRects(match);
					});
				}
				return Area(massageTutorial.partArea, auto);
			}
			return (List<RectTransform>)(object)new NullReferenceException();
		}

		internal List<RectTransform> _003CGuideRoutine_003Eb__12()
		{
			Func<string, bool> match = _003C_003E9__13;
			if (_003C_003E9__13 == null)
			{
				match = (_003C_003E9__13 = (string p) => p == firstPart);
			}
			return PartRects(match);
		}

		internal bool _003CGuideRoutine_003Eb__13(string p)
		{
			return p == firstPart;
		}

		internal bool _003CGuideRoutine_003Eb__1()
		{
			//IL_007c: Expected I4, but got Obj
			bool flag = list != null;
			if (!flag)
			{
				return flag;
			}
			ActionListPanel actionListPanel = list;
			if ((object)list != null)
			{
				return actionListPanel.currentPart == firstPart;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal bool _003CGuideRoutine_003Eb__2()
		{
			//IL_017e: Expected I4, but got Obj
			//IL_010d: Expected Obj, but got I4
			//IL_012d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0132: Expected I4, but got Unknown
			bool flag = order != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)order != null)
			{
				List<string> selectedParts = order.GetSelectedParts();
				Predicate<string> match = _003C_003E9__14;
				if (_003C_003E9__14 == null)
				{
					match = (_003C_003E9__14 = (Predicate<object>)((string p) => p == firstPart));
				}
				if (selectedParts != null)
				{
					List<object> list = ((List<object>)(object)selectedParts).FindAll((Predicate<object>)match);
					if (list != null)
					{
						object obj = list._size - 3;
						int num = list._size ^ 3;
						int num2 = list._size ^ obj;
						int num3 = num & num2;
						bool flag2 = num3 < 0;
						bool flag3 = (nint)obj < 0;
						return flag3 == flag2;
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal bool _003CGuideRoutine_003Eb__14(string p)
		{
			return p == firstPart;
		}

		internal List<RectTransform> _003CGuideRoutine_003Eb__3()
		{
			if (list != null)
			{
				ActionListPanel actionListPanel = list;
				if ((object)list == null)
				{
					goto IL_0133;
				}
				if (actionListPanel.currentPart == secondPart)
				{
					return ListRects();
				}
			}
			MassageTutorial massageTutorial = _003C_003E4__this;
			if ((object)_003C_003E4__this != null)
			{
				Func<List<RectTransform>> auto = _003C_003E9__15;
				if (_003C_003E9__15 == null)
				{
					auto = (_003C_003E9__15 = () =>
					{
						Func<string, bool> match = _003C_003E9__16;
						if (_003C_003E9__16 == null)
						{
							match = (_003C_003E9__16 = (string p) => p == secondPart);
						}
						return PartRects(match);
					});
				}
				return Area(massageTutorial.secondPartArea, auto);
			}
			goto IL_0133;
			IL_0133:
			return (List<RectTransform>)(object)new NullReferenceException();
		}

		internal List<RectTransform> _003CGuideRoutine_003Eb__15()
		{
			Func<string, bool> match = _003C_003E9__16;
			if (_003C_003E9__16 == null)
			{
				match = (_003C_003E9__16 = (string p) => p == secondPart);
			}
			return PartRects(match);
		}

		internal bool _003CGuideRoutine_003Eb__16(string p)
		{
			return p == secondPart;
		}

		internal bool _003CGuideRoutine_003Eb__4()
		{
			//IL_0069: Expected I4, but got Obj
			bool flag = order != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)order != null)
			{
				return order.IsFull;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal int _003CGuideRoutine_003Eb__5()
		{
			//IL_00a2: Expected I4, but got Obj
			if (list != null)
			{
				ActionListPanel actionListPanel = list;
				if ((object)list != null)
				{
					bool flag = actionListPanel.currentPart == secondPart;
					bool flag2 = !flag;
					return (!flag2) ? 1 : 0;
				}
				NullReferenceException ex = new NullReferenceException();
				return (int)ex;
			}
			return 0;
		}

		internal bool _003CGuideRoutine_003Eb__6()
		{
			//IL_0069: Expected I4, but got Obj
			bool flag = order != null;
			if (!flag)
			{
				return flag;
			}
			ActionOrderManager actionOrderManager = order;
			if ((object)order != null)
			{
				return actionOrderManager.IsConfirming;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal List<RectTransform> _003CGuideRoutine_003Eb__7()
		{
			if (order != null)
			{
				if ((object)order == null)
				{
					goto IL_01e5;
				}
				if (order.IsFull)
				{
					RectTransform area;
					if (!(Instance != null))
					{
						area = null;
					}
					else
					{
						MassageTutorial massageTutorial = Instance;
						if ((object)Instance == null)
						{
							goto IL_01e5;
						}
						area = massageTutorial.confirmArea;
					}
					Func<List<RectTransform>> auto = AutoConfirmRects;
					return Area(area, auto);
				}
			}
			if (list != null)
			{
				ActionListPanel actionListPanel = list;
				if ((object)list == null)
				{
					goto IL_01e5;
				}
				if (!(actionListPanel.currentPart != firstPart))
				{
					return ListRects();
				}
			}
			MassageTutorial massageTutorial2 = _003C_003E4__this;
			if ((object)_003C_003E4__this != null)
			{
				Func<List<RectTransform>> auto2 = _003C_003E9__17;
				if (_003C_003E9__17 == null)
				{
					auto2 = (_003C_003E9__17 = () =>
					{
						Func<string, bool> match = _003C_003E9__18;
						if (_003C_003E9__18 == null)
						{
							match = (_003C_003E9__18 = (string p) => p == firstPart);
						}
						return PartRects(match);
					});
				}
				return Area(massageTutorial2.partArea, auto2);
			}
			goto IL_01e5;
			IL_01e5:
			return (List<RectTransform>)(object)new NullReferenceException();
		}

		internal List<RectTransform> _003CGuideRoutine_003Eb__17()
		{
			Func<string, bool> match = _003C_003E9__18;
			if (_003C_003E9__18 == null)
			{
				match = (_003C_003E9__18 = (string p) => p == firstPart);
			}
			return PartRects(match);
		}

		internal bool _003CGuideRoutine_003Eb__18(string p)
		{
			return p == firstPart;
		}

		internal bool _003CGuideRoutine_003Eb__8()
		{
			//IL_0069: Expected I4, but got Obj
			bool flag = order != null;
			if (!flag)
			{
				return flag;
			}
			ActionOrderManager actionOrderManager = order;
			if ((object)order != null)
			{
				return actionOrderManager.IsConfirming;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal int _003CGuideRoutine_003Eb__9()
		{
			//IL_011d: Expected I4, but got Obj
			if (order != null)
			{
				if ((object)order == null)
				{
					goto IL_010f;
				}
				if (order.IsFull)
				{
					return 2;
				}
			}
			if (list != null)
			{
				ActionListPanel actionListPanel = list;
				if ((object)list != null)
				{
					bool flag = actionListPanel.currentPart == firstPart;
					bool flag2 = !flag;
					return (!flag2) ? 1 : 0;
				}
				goto IL_010f;
			}
			return 0;
			IL_010f:
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	[CompilerGenerated]
	private sealed class _003CCardInRoutine_003Ed__120 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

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
		public _003CCardInRoutine_003Ed__120(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private unsafe bool MoveNext()
		{
			//IL_01f8: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_0085: Expected I4, but got I8
			//IL_021e: Expected I4, but got Obj
			//IL_0052: Expected I4, but got I8
			//IL_00fe: Expected VT, but got Ref
			MassageTutorial massageTutorial = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_01db;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_011e;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						LayoutRebuilder.ForceRebuildLayoutImmediate(massageTutorial.card);
						if ((object)massageTutorial.card != null)
						{
							Rect rect = massageTutorial.card.rect;
							object obj2 = default;
							Vector2 size = default;
							Vector2 anchoredPosition = _003C_003E4__this.CardPosition((Rect)(&obj2), size);
							massageTutorial.card.anchoredPosition = anchoredPosition;
							goto IL_011e;
						}
					}
				}
				goto IL_0210;
			}
			_003C_003E1__state = -1;
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
			IL_0210:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_01db:
			return false;
			IL_011e:
			if (1f > massageTutorial.sceneVisible)
			{
				if ((object)massageTutorial.cardGroup != null)
				{
					massageTutorial.cardGroup.alpha = massageTutorial.sceneVisible;
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				}
			}
			else if ((object)massageTutorial.cardGroup != null)
			{
				massageTutorial.cardGroup.alpha = 1f;
				goto IL_01db;
			}
			goto IL_0210;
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

	[CompilerGenerated]
	private sealed class _003CClickStep_003Ed__85 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

		public Func<List<RectTransform>> rects;

		public int step;

		public int total;

		public string key;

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
		public _003CClickStep_003Ed__85(int _003C_003E1__state)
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
			//IL_0103: Expected I4, but got I8
			//IL_02b7: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0085: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			MassageTutorial massageTutorial = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_02a3;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_02a9;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_02a9;
					}
					massageTutorial.clicked = false;
				}
				if (!massageTutorial.clicked && !massageTutorial.skipRequested)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					goto IL_02a9;
				}
				if (!massageTutorial.skipRequested)
				{
					Func<List<RectTransform>> func = rects;
					List<RectTransform> list = default;
					if (rects != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v220.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
					else
					{
						list = null;
					}
					if (rects == null || (list != null && list._size != 0))
					{
						_003C_003E4__this.SetHole(list);
						string newTitleKey = key + "_title";
						string text = key + "_body";
						string newBodyKey = default;
						bool interactive = default;
						_003C_003E4__this.ShowCard(step, total, newTitleKey, newBodyKey, interactive);
						if ((object)massageTutorial.blocker != null)
						{
							massageTutorial.blocker.SetActive(value: true);
							massageTutorial.clicked = false;
							WaitForSeconds waitForSeconds = new WaitForSeconds(0.25f);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 1;
							return true;
						}
						goto IL_02a9;
					}
				}
			}
			goto IL_02a3;
			IL_02a9:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_02a3:
			return false;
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

	[CompilerGenerated]
	private sealed class _003CCloseRoutine_003Ed__132 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

		public Action done;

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
		public _003CCloseRoutine_003Ed__132(int _003C_003E1__state)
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
			//IL_0031: Expected I4, but got I8
			//IL_00b5: Expected I4, but got I8
			//IL_0126: Expected I4, but got Obj
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					IEnumerator enumerator = _003C_003E4__this.FadeRoot(0f);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 1;
					return true;
				}
				goto IL_0118;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					goto IL_0118;
				}
				_003C_003E4__this.SetHole(null);
				Action action = done;
				if (done != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v97.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
			return false;
			IL_0118:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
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

	[CompilerGenerated]
	private sealed class _003CDoStep_003Ed__86 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

		public Func<bool> done;

		public Func<List<RectTransform>> rects;

		public int step;

		public int total;

		public string key;

		public Func<int> phase;

		private int _003ClastPhase_003E5__2;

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
		public _003CDoStep_003Ed__86(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private unsafe bool MoveNext()
		{
			//IL_0385: Expected I4, but got I8
			//IL_0489: Expected I4, but got Obj
			//IL_0043: Expected Obj, but got I4
			//IL_019f: Expected I4, but got I8
			//IL_005a: Unknown result type (might be due to invalid IL or missing references)
			//IL_005f: Expected Obj, but got Unknown
			//IL_00ba: Expected I4, but got I8
			//IL_009c: Expected I4, but got I8
			//IL_0158: Expected VT, but got Ref
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A72D9]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			MassageTutorial massageTutorial = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 != 1)
						{
							goto IL_046d;
						}
						_003C_003E1__state = -1;
						goto IL_04b2;
					}
					Func<List<RectTransform>> func = rects;
					_003C_003E1__state = -1;
					if (rects != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v147.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
						if ((object)_003C_003E4__this != null)
						{
							List<RectTransform> hole = default;
							_003C_003E4__this.SetHole(hole);
							if ((object)massageTutorial.card != null)
							{
								Rect rect = massageTutorial.card.rect;
								object obj3 = default;
								Vector2 size = default;
								Vector2 anchoredPosition = _003C_003E4__this.CardPosition((Rect)(&obj3), size);
								massageTutorial.card.anchoredPosition = anchoredPosition;
								string text = null;
								int num = 0;
								goto IL_04b2;
							}
						}
					}
				}
				else
				{
					Func<List<RectTransform>> func2 = rects;
					_003C_003E1__state = -1;
					if (rects != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v59.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
						if ((object)_003C_003E4__this != null)
						{
							List<RectTransform> hole2 = default;
							_003C_003E4__this.SetHole(hole2);
							string text2 = key + "_title";
							string text3 = key + "_body";
							string newBodyKey = default;
							bool interactive = default;
							_003C_003E4__this.ShowCard(step, total, text2, newBodyKey, interactive);
							int num2 = default;
							if (phase != null)
							{
								Func<int> func3 = phase;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v537 @ rcx_v29 (System.Func`1<System.Int32>)+18] (should have been resolved before IL gen)");
							}
							else
							{
								num2 = 0;
							}
							_003ClastPhase_003E5__2 = num2;
							string text = text2;
							int num = total;
							goto IL_04b2;
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (massageTutorial.skipRequested)
					{
						goto IL_046d;
					}
					Func<bool> func4 = done;
					if (done != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v152 @ rcx_v7 (System.Func`1<System.Boolean>)+18] (should have been resolved before IL gen)");
						object obj4 = default;
						if (obj4 != null)
						{
							goto IL_046d;
						}
						if ((object)massageTutorial.blocker != null)
						{
							massageTutorial.blocker.SetActive(value: false);
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							goto IL_0524;
						}
					}
				}
			}
			goto IL_047b;
			IL_046d:
			return false;
			IL_047b:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0524:
			return true;
			IL_04b2:
			Func<bool> func5 = done;
			if (done != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v154 @ rcx_v13 (System.Func`1<System.Boolean>)+18] (should have been resolved before IL gen)");
				object obj5 = default;
				if (obj5 == null)
				{
					if ((object)_003C_003E4__this == null)
					{
						goto IL_047b;
					}
					if ((massageTutorial.skipRequested ? 1 : 0) == (nint)obj5)
					{
						int num3;
						if (phase != null)
						{
							Func<int> func6 = phase;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v561 @ rcx_v19 (System.Func`1<System.Int32>)+18] (should have been resolved before IL gen)");
							int num4 = default;
							num3 = num4;
						}
						else
						{
							num3 = 0;
						}
						_003C_003E2__current = null;
						if (num3 == _003ClastPhase_003E5__2)
						{
							_003C_003E1__state = 3;
						}
						else
						{
							_003ClastPhase_003E5__2 = num3;
							_003C_003E1__state = 2;
						}
						goto IL_0524;
					}
				}
				goto IL_046d;
			}
			goto IL_047b;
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

	[CompilerGenerated]
	private sealed class _003CFadeRoot_003Ed__131 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

		public float target;

		private float _003Cstart_003E5__2;

		private float _003Ct_003E5__3;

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
		public _003CFadeRoot_003Ed__131(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_01bc: Expected I4, but got I8
			//IL_03bb: Expected I4, but got Obj
			//IL_0286: Expected F4, but got I4
			MassageTutorial massageTutorial = _003C_003E4__this;
			float num;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (!(massageTutorial.root != null))
					{
						goto IL_03a7;
					}
					if ((object)massageTutorial.root != null)
					{
						GameObject gameObject = massageTutorial.root.gameObject;
						if ((object)gameObject != null)
						{
							gameObject.SetActive(value: true);
							if ((object)massageTutorial.rootGroup != null)
							{
								bool flag = target < 0f;
								bool flag2 = target == 0f;
								bool flag3 = !flag;
								bool flag4 = !flag2;
								bool blocksRaycasts = flag4 & flag3;
								massageTutorial.rootGroup.blocksRaycasts = blocksRaycasts;
								if ((object)massageTutorial.rootGroup != null)
								{
									float alpha = massageTutorial.rootGroup.alpha;
									_003Cstart_003E5__2 = alpha;
									_003Ct_003E5__3 = 0f;
									num = _003Ct_003E5__3;
									goto IL_01ff;
								}
							}
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_03a7;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				num = (_003Ct_003E5__3 = unscaledDeltaTime + _003Ct_003E5__3);
				if ((object)_003C_003E4__this != null)
				{
					goto IL_01ff;
				}
			}
			goto IL_03ad;
			IL_03ad:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_03a7:
			return false;
			IL_01ff:
			if (0.3f > num)
			{
				float num2 = _003Ct_003E5__3 / 0.3f;
				if (!(0f > num2))
				{
					if (num2 > 1f)
					{
						num2 = 1f;
					}
				}
				else
				{
					num2 = 0f;
				}
				if ((object)massageTutorial.rootGroup != null)
				{
					float num3 = target - _003Cstart_003E5__2;
					float num4 = num3 * num2;
					float alpha2 = num4 + _003Cstart_003E5__2;
					massageTutorial.rootGroup.alpha = alpha2;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)massageTutorial.rootGroup != null)
			{
				massageTutorial.rootGroup.alpha = target;
				if (0f < target)
				{
					goto IL_03a7;
				}
				if ((object)massageTutorial.root != null)
				{
					GameObject gameObject2 = massageTutorial.root.gameObject;
					if ((object)gameObject2 != null)
					{
						gameObject2.SetActive(value: false);
						goto IL_03a7;
					}
				}
			}
			goto IL_03ad;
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

	[CompilerGenerated]
	private sealed class _003CFollowSceneFade_003Ed__130 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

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
		public _003CFollowSceneFade_003Ed__130(int _003C_003E1__state)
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
			//IL_01ad: Expected I4, but got I8
			//IL_02ce: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0052: Expected I4, but got I8
			MassageTutorial massageTutorial = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag && (nint)obj != 1)
				{
					goto IL_02f7;
				}
				_003C_003E1__state = -1;
				if (!(FadeInOut.Instance != null))
				{
					goto IL_016c;
				}
				if ((object)FadeInOut.Instance != null)
				{
					float blackAlpha = FadeInOut.Instance.BlackAlpha;
					if (!(blackAlpha > 0.001f))
					{
						goto IL_016c;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDD20");
					FadeInOut fadeInOut = default;
					if ((object)fadeInOut != null)
					{
						float blackAlpha2 = fadeInOut.BlackAlpha;
						if ((object)_003C_003E4__this != null)
						{
							float sceneVisible = 1f - blackAlpha2;
							massageTutorial.sceneVisible = sceneVisible;
							_003C_003E2__current = null;
							_003C_003E1__state = 2;
							return true;
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null && (object)massageTutorial.root != null)
				{
					GameObject gameObject = massageTutorial.root.gameObject;
					if ((object)gameObject != null)
					{
						gameObject.SetActive(value: true);
						if ((object)massageTutorial.rootGroup != null)
						{
							massageTutorial.rootGroup.blocksRaycasts = true;
							if ((object)massageTutorial.rootGroup != null)
							{
								massageTutorial.rootGroup.alpha = 1f;
								massageTutorial.sceneVisible = 0f;
								_003C_003E2__current = null;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
				}
			}
			goto IL_02c0;
			IL_02c0:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_02f7:
			return false;
			IL_016c:
			if ((object)_003C_003E4__this == null)
			{
				goto IL_02c0;
			}
			massageTutorial.sceneVisible = 1f;
			goto IL_02f7;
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

	[CompilerGenerated]
	private sealed class _003CGuideRoutine_003Ed__81 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

		public bool fromSceneStart;

		private _003C_003Ec__DisplayClass81_0 _003C_003E8__1;

		private int _003Cstep_003E5__2;

		private float _003Cwait_003E5__3;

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
		public _003CGuideRoutine_003Ed__81(int _003C_003E1__state)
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
			//IL_0012: Expected Obj, but got I8
			//IL_002c: Expected Obj, but got I8
			while (true)
			{
				int num = _003C_003E1__state;
				if (_003C_003E1__state > 23)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ rdx_v1+59235C+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v64 @ rcx_v3 (should have been resolved before IL gen)");
			}
			return false;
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

	[CompilerGenerated]
	private sealed class _003CGuideTip_003Ed__82 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

		public string key;

		public Func<List<RectTransform>> rects;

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
		public _003CGuideTip_003Ed__82(int _003C_003E1__state)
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
			//IL_0108: Expected I4, but got I8
			//IL_00a7: Expected I4, but got I8
			//IL_005d: Expected I4, but got I8
			//IL_0085: Expected I, but got Obj
			//IL_0173: Expected I, but got Obj
			//IL_06bb: Expected I4, but got Obj
			//IL_039d: Expected I, but got Obj
			//IL_03d0: Expected I, but got Obj
			//IL_0448: Expected I, but got Obj
			//IL_0458: Expected Obj, but got I
			//IL_0216: Expected I, but got Obj
			//IL_0220: Expected I, but got Obj
			//IL_04fe: Expected I, but got Obj
			//IL_050e: Expected Obj, but got I
			//IL_02be: Expected I, but got Obj
			//IL_02c8: Expected I, but got Obj
			//IL_0591: Expected I, but got Obj
			//IL_05a1: Expected Obj, but got I
			//IL_0302: Expected I, but got Obj
			//IL_030f: Expected I, but got Obj
			MassageTutorial massageTutorial = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				nint num = _003C_003E1__state - 1;
				if (!flag)
				{
					if (num != 1)
					{
						goto IL_0040;
					}
					_003C_003E1__state = -1;
					bool flag2 = (object)_003C_003E4__this == null;
					nint num2 = 4;
					num = (nint)typeof(object[]);
					if (flag2)
					{
						goto IL_0643;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0643;
					}
					massageTutorial.clicked = false;
				}
				if (!massageTutorial.clicked)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				}
				goto IL_0040;
			}
			_003C_003E1__state = -1;
			object[] array;
			object obj13 = default;
			if ((object)_003C_003E4__this != null)
			{
				List<RectTransform> list2;
				if (!massageTutorial.skipRequested && !Seen(key))
				{
					nint num3 = (nint)rects;
					bool flag3 = rects == null;
					nint num = _003C_003E1__state;
					if (flag3)
					{
						goto IL_0643;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v140 @ rcx_v38 (Il2CppClass<System.Object[]>)+18] (should have been resolved before IL gen)");
					List<RectTransform> list = default;
					bool flag4 = list == null;
					list2 = list;
					if (!flag4)
					{
						bool flag5 = list._size == 0;
						list2 = list;
						if (!flag5)
						{
							MarkSeen(key);
							bool flag6 = key == null;
							nint num2 = unchecked((nint)null);
							num = (nint)rects;
							if (!flag6)
							{
								string text = key.Replace("massage_", "");
								_003C_003E4__this.SetHole(list);
								string newTitleKey = text + "_title";
								string text2 = text + "_body";
								string newBodyKey = default;
								bool interactive = default;
								_003C_003E4__this.ShowCard(0, 0, newTitleKey, newBodyKey, interactive);
								bool flag7 = (object)massageTutorial.skipButton == null;
								num2 = unchecked((nint)null);
								num = (nint)key;
								if (!flag7)
								{
									massageTutorial.skipButton.SetActive(value: false);
									bool flag8 = (object)massageTutorial.blocker == null;
									num2 = unchecked((nint)null);
									num = (nint)massageTutorial.skipButton;
									if (!flag8)
									{
										massageTutorial.blocker.SetActive(value: true);
										WaitForSeconds waitForSeconds = new WaitForSeconds(0.25f);
										_003C_003E2__current = waitForSeconds;
										_003C_003E1__state = 1;
										return true;
									}
								}
							}
							goto IL_0643;
						}
					}
				}
				else
				{
					list2 = null;
				}
				array = new object[4];
				if (key != null)
				{
					nint num4 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v507 @ rdx_v35 (Il2CppClass<System.Object[]>)+40]");
					nint num2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag9 = obj == null;
					nint num = (nint)key;
					if (flag9)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length > 0)
				{
					array[0] = key;
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object obj3 = default;
					if (obj3 != null)
					{
						nint num5 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v702 @ rdx_v33 (Il2CppClass<System.Object[]>)+40]");
						object obj4 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj5 = default;
						bool flag10 = obj5 == null;
						object obj6 = obj3;
						if (flag10)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							object obj7 = default;
							throw obj7;
						}
					}
					if (array.Length > 1)
					{
						array[1] = obj3;
						bool flag11 = Seen(key);
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object obj8 = default;
						if (obj8 != null)
						{
							nint num6 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v794 @ rdx_v31 (Il2CppClass<System.Object[]>)+40]");
							object obj9 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj10 = default;
							bool flag12 = obj10 == null;
							object obj11 = obj8;
							if (flag12)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								object obj12 = default;
								throw obj12;
							}
						}
						if (array.Length > 2)
						{
							array[2] = obj8;
							if (list2 == null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								if (obj13 == null)
								{
									goto IL_05d0;
								}
							}
							nint num7 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v854 @ rdx_v29 (Il2CppClass<System.Object[]>)+40]");
							object obj14 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj15 = default;
							bool flag13 = obj15 == null;
							object obj16 = obj13;
							if (!flag13)
							{
								goto IL_05d0;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							object obj17 = default;
							throw obj17;
						}
					}
				}
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
			}
			goto IL_0643;
			IL_0040:
			return false;
			IL_05d0:
			array[3] = obj13;
			string message = string.Format("[MassageTutorial] {0} after guide skipped (skip={1}, seen={2}, targets={3})", array);
			Debug.Log(message);
			return false;
			IL_0643:
			throw new NullReferenceException();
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

	[CompilerGenerated]
	private sealed class _003CTipRoutine_003Ed__91 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

		public TipDef tip;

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
		public _003CTipRoutine_003Ed__91(int _003C_003E1__state)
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
			//IL_0012: Expected Obj, but got I8
			//IL_002c: Expected Obj, but got I8
			while (true)
			{
				int num = _003C_003E1__state;
				if (_003C_003E1__state > 7)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rdx_v1+59415C+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v52 @ rcx_v3 (should have been resolved before IL gen)");
			}
			return false;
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

	[CompilerGenerated]
	private sealed class _003CWaitMassage_003Ed__83 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageTutorial _003C_003E4__this;

		public Func<List<RectTransform>> next;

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
		public _003CWaitMassage_003Ed__83(int _003C_003E1__state)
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
			//IL_0012: Expected Obj, but got I8
			//IL_002c: Expected Obj, but got I8
			while (true)
			{
				int num = _003C_003E1__state;
				if (_003C_003E1__state > 6)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v53 @ rcx_v2+595AC0+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v56 @ rdx_v2 (should have been resolved before IL gen)");
			}
			return false;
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

	private bool guideMassageDone;

	private const string GuideKey = "massage_guide";

	private const int OrderCount = 3;

	[Header("Debug")]
	[Tooltip("Show the first-visit guide even if the save says it was already seen")]
	[SerializeField]
	private bool forceGuide;

	[Tooltip("Editor only: turn the guide and tips off entirely (ignored in builds)")]
	[SerializeField]
	private bool disableInEditor;

	[Tooltip("Editor only: treat the first-visit guide as already seen, tips still show (ignored in builds)")]
	[SerializeField]
	private bool skipGuideInEditor;

	[Header("Highlight Areas (optional)")]
	[Tooltip("Relaxation / Arousal gauges (step 2). Empty = auto")]
	[SerializeField]
	private RectTransform gaugeArea;

	[Tooltip("Affection / Rage (step 3, rejection tip). Empty = auto")]
	[SerializeField]
	private RectTransform bondArea;

	[Tooltip("Order memo (step 4). Empty = auto")]
	[SerializeField]
	private RectTransform orderArea;

	[Tooltip("Shoulder - first order part, also the part of the repeat combo (steps 5, 11). Empty = auto")]
	[SerializeField]
	private RectTransform partArea;

	[Tooltip("Back - second order part (step 7). Empty = auto")]
	[SerializeField]
	private RectTransform secondPartArea;

	[Tooltip("Action list panel (steps 6, 7, 11). Empty = auto")]
	[SerializeField]
	private RectTransform actionListArea;

	[Tooltip("Action slots + rejection chance (step 8). Empty = auto")]
	[SerializeField]
	private RectTransform slotsArea;

	[Tooltip("Confirm button (steps 9, 11). Empty = auto")]
	[SerializeField]
	private RectTransform confirmArea;

	[Tooltip("S / M (steps 10, 12, leaning tip). Empty = auto")]
	[SerializeField]
	private RectTransform smArea;

	[Tooltip("Top / Bottom clothes buttons (step 13, sleep tip). Empty = auto")]
	[SerializeField]
	private RectTransform clothesArea;

	[Tooltip("Next button + time gauge (step 14). Empty = auto")]
	[SerializeField]
	private RectTransform nextArea;

	[Tooltip("Arousal gauge (route tip after choosing S/M). Empty = auto")]
	[SerializeField]
	private RectTransform arousalArea;

	[Header("Timing")]
	[Tooltip("Pause before the guide shows when replayed (F9). On scene entry it fades in with the scene")]
	[SerializeField]
	private float startDelay;

	[Tooltip("Pause after the situation happens before its tip card shows")]
	[SerializeField]
	private float tipDelay;

	[Header("Look")]
	[SerializeField]
	private Color dimColor;

	[SerializeField]
	private Color cardColor;

	[SerializeField]
	private Color titleColor;

	[SerializeField]
	private Color bodyColor;

	[SerializeField]
	private Color accentColor;

	[SerializeField]
	private Color frameColor;

	[SerializeField]
	private float holePadding;

	[SerializeField]
	private float cardWidth;

	[SerializeField]
	private int titleSize;

	[SerializeField]
	private int bodySize;

	[SerializeField]
	private int hintSize;

	private bool guidePending;

	private bool tipsReady;

	private bool sawConfirmAfterGuide;

	private bool guideRunning;

	private bool ordersReleased;

	private bool tipShowing;

	private bool skipRequested;

	private bool clicked;

	private readonly Queue<TipDef> tipQueue;

	private readonly HashSet<string> queuedTips;

	private float startS;

	private float startM;

	private RectTransform root;

	private CanvasGroup rootGroup;

	private readonly RectTransform[] dims;

	private RectTransform frame;

	private Image frameImage;

	private GameObject blocker;

	private RectTransform card;

	private CanvasGroup cardGroup;

	private Text stepText;

	private Text titleText;

	private Text bodyText;

	private Text hintText;

	private GameObject skipButton;

	private Text skipText;

	private Rect hole;

	private bool interactiveHint;

	private string titleKey;

	private string bodyKey;

	private string stepLabel;

	private float tipCheckTimer;

	private readonly List<Graphic> boundsGraphics;

	private float sceneVisible;

	public static MassageTutorial Instance { get; private set; }

	public static bool IsRunning
	{
		get
		{
			//IL_0071: Expected I4, but got Obj
			bool flag = Instance != null;
			if (!flag)
			{
				return flag;
			}
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance != null)
			{
				if (massageTutorial.guideRunning)
				{
					return true;
				}
				MassageTutorial massageTutorial2 = Instance;
				if ((object)Instance != null)
				{
					return massageTutorial2.tipShowing;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public static bool BlocksOrders
	{
		get
		{
			//IL_009b: Expected I4, but got Obj
			bool flag = Instance != null;
			if (!flag)
			{
				return flag;
			}
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance != null)
			{
				if (massageTutorial.guidePending)
				{
					MassageTutorial massageTutorial2 = Instance;
					if ((object)Instance == null)
					{
						goto IL_008d;
					}
					if (!massageTutorial2.ordersReleased)
					{
						return true;
					}
				}
				MassageTutorial massageTutorial3 = Instance;
				if ((object)Instance != null)
				{
					return massageTutorial3.tipShowing;
				}
			}
			goto IL_008d;
			IL_008d:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public static bool IsGuiding
	{
		get
		{
			//IL_0044: Expected I4, but got Obj
			bool flag = Instance != null;
			if (!flag)
			{
				return flag;
			}
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance != null)
			{
				return massageTutorial.guidePending;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public static bool SuppressRejection
	{
		get
		{
			//IL_00b0: Expected I4, but got Obj
			if (Instance != null)
			{
				MassageTutorial massageTutorial = Instance;
				if ((object)Instance != null)
				{
					if (!massageTutorial.guideRunning)
					{
						goto IL_009c;
					}
					MassageTutorial massageTutorial2 = Instance;
					if ((object)Instance != null)
					{
						if (massageTutorial2.guideMassageDone)
						{
							goto IL_009c;
						}
						MassageTutorial massageTutorial3 = Instance;
						if ((object)Instance != null)
						{
							return !massageTutorial3.skipRequested;
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			goto IL_009c;
			IL_009c:
			return false;
		}
	}

	private static MassageState Session
	{
		get
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				return massageStateManager.State;
			}
			return (MassageState)(object)new NullReferenceException();
		}
	}

	private void Awake()
	{
		Instance = this;
		Action value = ApplyTexts;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = ApplyTexts;
		LanguageManager.OnLanguageChanged -= value;
		Action<string> value2 = HandlePartChanged;
		PartCondition.OnChanged -= value2;
		if (root != null)
		{
			GameObject obj = root.gameObject;
			UnityEngine.Object.Destroy(obj);
		}
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Start()
	{
		//IL_00cb: Expected Obj, but got I4
		//IL_027b: Expected Obj, but got I4
		//IL_02b8: Expected Obj, but got I4
		if (disableInEditor)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1807F5DA0");
			object obj = default;
			if (obj != null)
			{
				enabled = false;
				return;
			}
		}
		Action<string> value = HandlePartChanged;
		PartCondition.OnChanged += value;
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		startS = nowPlayer.s;
		DataManager instance2 = DataManager.instance;
		PlayerData nowPlayer2 = instance2.nowPlayer;
		bool flag = !forceGuide;
		startM = nowPlayer2.m;
		object obj2 = 0;
		Predicate<object> predicate = null;
		nint num = 0;
		if (!flag)
		{
			DataManager instance3 = DataManager.instance;
			PlayerData nowPlayer3 = instance3.nowPlayer;
			Predicate<object> predicate2 = (Predicate<object>)_003C_003Ec._003C_003E9__79_0;
			bool flag2 = _003C_003Ec._003C_003E9__79_0 != null;
			obj2 = 0;
			if (!flag2)
			{
				predicate2 = (Predicate<object>)(_003C_003Ec._003C_003E9__79_0 = (Predicate<object>)((string k) =>
				{
					//IL_0058: Expected I4, but got Obj
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A72C2]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					if (k == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					return k.StartsWith("massage_");
				}));
				obj2 = 0;
			}
			int num2 = ((List<object>)(object)nowPlayer3.seenTutorials).RemoveAll(predicate2);
			predicate = predicate2;
			num = 0;
		}
		if (skipGuideInEditor)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1807F5DA0");
			object obj3 = default;
			if (obj3 != null)
			{
				if (forceGuide)
				{
					goto IL_01c9;
				}
				MarkSeen("massage_guide");
			}
		}
		if (forceGuide)
		{
			goto IL_01c9;
		}
		bool flag3 = Seen("massage_guide");
		bool flag4 = (byte)((flag3 ? 1u : 0u) ^ 1u) != 0;
		goto IL_02bd;
		IL_02bd:
		guidePending = flag4;
		if (flag4)
		{
			IEnumerator routine = GuideRoutine(fromSceneStart: true);
			Coroutine coroutine = StartCoroutine(routine);
		}
		return;
		IL_01c9:
		flag4 = true;
		goto IL_02bd;
	}

	public void Replay()
	{
		if (guideRunning || tipShowing)
		{
			return;
		}
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		Predicate<object> match = (Predicate<object>)_003C_003Ec._003C_003E9__80_0;
		if (_003C_003Ec._003C_003E9__80_0 == null)
		{
			match = (Predicate<object>)(_003C_003Ec._003C_003E9__80_0 = (Predicate<object>)((string k) =>
			{
				//IL_0058: Expected I4, but got Obj
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A72C3]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if (k == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				return k.StartsWith("massage_");
			}));
		}
		int num = ((List<object>)(object)nowPlayer.seenTutorials).RemoveAll(match);
		queuedTips.Clear();
		tipQueue.Clear();
		guidePending = true;
		ordersReleased = false;
		IEnumerator routine = GuideRoutine(fromSceneStart: false);
		Coroutine coroutine = StartCoroutine(routine);
	}

	[IteratorStateMachine(typeof(_003CGuideRoutine_003Ed__81))]
	private IEnumerator GuideRoutine(bool fromSceneStart)
	{
		_003CGuideRoutine_003Ed__81 obj = new _003CGuideRoutine_003Ed__81(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.fromSceneStart = fromSceneStart;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CGuideTip_003Ed__82))]
	private IEnumerator GuideTip(string key, Func<List<RectTransform>> rects)
	{
		_003CGuideTip_003Ed__82 obj = new _003CGuideTip_003Ed__82(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.key = key;
		obj.rects = rects;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CWaitMassage_003Ed__83))]
	private IEnumerator WaitMassage(Func<List<RectTransform>> next)
	{
		_003CWaitMassage_003Ed__83 obj = new _003CWaitMassage_003Ed__83(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.next = next;
		return obj;
	}

	private void EndGuide()
	{
		tipsReady = false;
		MarkSeen("massage_guide");
		ArinRequest arinRequest = ArinRequest.Instance;
		if ((object)ArinRequest.Instance != null)
		{
			arinRequest.fixedOrder = null;
		}
		ordersReleased = true;
		guidePending = false;
		Action done = () =>
		{
			guideRunning = false;
		};
		IEnumerator routine = CloseRoutine(done);
		Coroutine coroutine = StartCoroutine(routine);
	}

	[IteratorStateMachine(typeof(_003CClickStep_003Ed__85))]
	private IEnumerator ClickStep(int step, int total, string key, Func<List<RectTransform>> rects)
	{
		_003CClickStep_003Ed__85 obj = new _003CClickStep_003Ed__85(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.step = step;
		obj.total = total;
		obj.key = key;
		Func<List<RectTransform>> rects2 = default;
		obj.rects = rects2;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CDoStep_003Ed__86))]
	private IEnumerator DoStep(int step, int total, string key, Func<List<RectTransform>> rects, Func<bool> done, Func<int> phase = null)
	{
		_003CDoStep_003Ed__86 obj = new _003CDoStep_003Ed__86(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.step = step;
		obj.total = total;
		obj.key = key;
		Func<List<RectTransform>> rects2 = default;
		obj.rects = rects2;
		Func<bool> done2 = default;
		obj.done = done2;
		Func<int> phase2 = default;
		obj.phase = phase2;
		return obj;
	}

	private void Update()
	{
		//IL_0438: Invalid comparison between I and F4
		if (guidePending)
		{
			return;
		}
		bool flag = DataManager.instance == null;
		if (flag)
		{
			return;
		}
		if (tipsReady != flag)
		{
			goto IL_00da;
		}
		UnityEngine.Object obj = ActionOrderManager.Instance;
		if (ActionOrderManager.Instance != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v225 @ rbx_v26 (UnityEngine.Object)+20]");
			if ((nint)0 != 0)
			{
				sawConfirmAfterGuide = true;
				goto IL_056d;
			}
		}
		if (sawConfirmAfterGuide)
		{
			tipsReady = true;
		}
		goto IL_056d;
		IL_00da:
		if (!tipShowing)
		{
			Queue<TipDef> queue = tipQueue;
			if (queue._size > 0 && IsCalm())
			{
				object tip = ((Queue<object>)(object)tipQueue).Dequeue();
				_003CTipRoutine_003Ed__91 obj2 = new _003CTipRoutine_003Ed__91(0);
				obj2._003C_003E1__state = 0;
				obj2._003C_003E4__this = this;
				obj2.tip = (TipDef)tip;
				Coroutine coroutine = StartCoroutine(obj2);
			}
		}
		float unscaledDeltaTime = Time.unscaledDeltaTime;
		if ((tipCheckTimer -= unscaledDeltaTime) > 0f)
		{
			return;
		}
		tipCheckTimer = 0.3f;
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (nowPlayer.smChoice != 0)
		{
			bool flag2 = nowPlayer.smChoice != 1;
			string key = "massage_tip_route_m";
			if (!flag2)
			{
				key = "massage_tip_route_s";
			}
			if (!Seen(key))
			{
				Func<List<RectTransform>> rects = ArousalRects;
				QueueTip(key, rects);
			}
		}
		if (!Seen("massage_tip_stiff"))
		{
			Func<string, bool> match = _003C_003Ec._003C_003E9__114_0;
			if (_003C_003Ec._003C_003E9__114_0 == null)
			{
				match = (_003C_003Ec._003C_003E9__114_0 = (string p) =>
				{
					//IL_0051: Expected I4, but got Obj
					bool flag3 = PartCondition.Instance != null;
					if (!flag3)
					{
						return flag3;
					}
					if ((object)PartCondition.Instance == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					return PartCondition.Instance.IsStiff(p);
				});
			}
			List<RectTransform> list = PartRects(match);
			if (list._size > 0)
			{
				Func<List<RectTransform>> rects2 = StiffRects;
				QueueTip("massage_tip_stiff", rects2);
			}
		}
		if (!Seen("massage_tip_pain"))
		{
			Func<string, bool> match2 = _003C_003Ec._003C_003E9__113_0;
			if (_003C_003Ec._003C_003E9__113_0 == null)
			{
				match2 = (_003C_003Ec._003C_003E9__113_0 = (string p) =>
				{
					//IL_0051: Expected I4, but got Obj
					bool flag3 = PartCondition.Instance != null;
					if (!flag3)
					{
						return flag3;
					}
					if ((object)PartCondition.Instance == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					return PartCondition.Instance.IsInPain(p);
				});
			}
			List<RectTransform> list2 = PartRects(match2);
			if (list2._size > 0)
			{
				Func<List<RectTransform>> rects3 = PainRects;
				QueueTip("massage_tip_pain", rects3);
			}
		}
		if (!Seen("massage_tip_reject"))
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v396 @ rax_v40+54]");
			if ((nint)0 > (nint)0)
			{
				Func<List<RectTransform>> rects4 = BondRects;
				QueueTip("massage_tip_reject", rects4);
			}
		}
		if (!Seen("massage_tip_sleep"))
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v397 @ rax_v36+1C]");
			if (!(0f < 100f))
			{
				Func<List<RectTransform>> rects5 = ClothesRects;
				QueueTip("massage_tip_sleep", rects5);
			}
		}
		DataManager instance2 = DataManager.instance;
		PlayerData nowPlayer2 = instance2.nowPlayer;
		if (Seen("massage_tip_sm"))
		{
			return;
		}
		float num = startS + 0.0001f;
		if (!(nowPlayer2.s > num))
		{
			float num2 = startM + 0.0001f;
			if (!(nowPlayer2.m > num2))
			{
				return;
			}
		}
		Func<List<RectTransform>> rects6 = SMRects;
		QueueTip("massage_tip_sm", rects6);
		return;
		IL_056d:
		if (!tipsReady)
		{
			return;
		}
		goto IL_00da;
	}

	private void HandlePartChanged(string part)
	{
		if (!guidePending && tipsReady && !Seen("massage_tip_pain") && PartCondition.Instance != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502750");
			PartCondition partCondition = default;
			if (partCondition.IsInPain(part))
			{
				Func<List<RectTransform>> rects = PainRects;
				QueueTip("massage_tip_pain", rects);
			}
		}
	}

	private void QueueTip(string key, Func<List<RectTransform>> rects)
	{
		if (queuedTips.Add(key))
		{
			TipDef tipDef = new TipDef();
			tipDef.key = key;
			tipDef.rects = rects;
			((Queue<object>)(object)tipQueue).Enqueue((object)tipDef);
		}
	}

	[IteratorStateMachine(typeof(_003CTipRoutine_003Ed__91))]
	private IEnumerator TipRoutine(TipDef tip)
	{
		_003CTipRoutine_003Ed__91 obj = new _003CTipRoutine_003Ed__91(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.tip = tip;
		return obj;
	}

	private static bool IsCalm()
	{
		//IL_03fb: Expected I4, but got Obj
		if (!(MassageStateManager.Instance != null))
		{
			goto IL_03e7;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if ((object)MassageStateManager.Instance != null)
		{
			MassageState massageState = massageStateManager.State;
			if (massageStateManager.State != null)
			{
				float num = massageState.time * 60f;
				if (!(0.5f > num) && massageState.rageCount <= 3)
				{
					UnityEngine.Object obj = ActionOrderManager.Instance;
					bool flag = ActionOrderManager.Instance == null;
					if (!flag)
					{
						if ((object)ActionOrderManager.Instance == null)
						{
							goto IL_03ed;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v87 @ rbx_v5 (UnityEngine.Object)+20]");
						if ((nint)0 == (flag ? 1 : 0))
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
							UnityEngine.Object obj2 = default;
							if (!(obj2 != null))
							{
								goto IL_01e5;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
							object obj3 = default;
							if (obj3 == null)
							{
								goto IL_03ed;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v111 @ rax_v47+20]");
							if ((nint)0 == 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
								object obj4 = default;
								if (obj4 == null)
								{
									goto IL_03ed;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v112 @ rax_v48+D9]");
								if ((nint)0 == 0)
								{
									goto IL_01e5;
								}
							}
						}
					}
				}
				goto IL_03e7;
			}
		}
		goto IL_03ed;
		IL_01e5:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
		UnityEngine.Object obj5 = default;
		bool flag2 = obj5 != null;
		bool flag3 = !flag2;
		UnityEngine.Object obj6 = null;
		if (!flag3)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
			SleepCutController sleepCutController = default;
			if ((object)sleepCutController == null)
			{
				goto IL_03ed;
			}
			bool isOpen = sleepCutController.IsOpen;
			obj6 = null;
			if (isOpen)
			{
				goto IL_03e7;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
		UnityEngine.Object obj7 = default;
		if (obj7 != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
			object obj8 = default;
			if (obj8 == null)
			{
				goto IL_03ed;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v114 @ rax_v42+B0]");
			if ((nint)0 != 0)
			{
				goto IL_03e7;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502690");
		UnityEngine.Object obj9 = default;
		if (obj9 != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502690");
			object obj10 = default;
			if (obj10 == null)
			{
				goto IL_03ed;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v115 @ rax_v40+160]");
			if ((nint)0 != 0)
			{
				goto IL_03e7;
			}
		}
		UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
		if (uIManager == null)
		{
			return true;
		}
		if ((object)uIManager != null)
		{
			return !uIManager.IsChangingPose;
		}
		goto IL_03ed;
		IL_03e7:
		return false;
		IL_03ed:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private static bool Seen(string key)
	{
		//IL_00a6: Expected I4, but got Obj
		bool flag = DataManager.instance != null;
		if (!flag)
		{
			return flag;
		}
		DataManager instance = DataManager.instance;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null && nowPlayer.seenTutorials != null)
			{
				return ((List<object>)(object)nowPlayer.seenTutorials).Contains((object)key);
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private static void MarkSeen(string key)
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		List<object> seenTutorials = (List<object>)(object)nowPlayer.seenTutorials;
		if (!((List<object>)(object)nowPlayer.seenTutorials).Contains((object)key))
		{
			int version = seenTutorials._version + 1;
			seenTutorials._version = version;
			object[] items = seenTutorials._items;
			if (seenTutorials._size >= items.Length)
			{
				((List<object>)(object)nowPlayer.seenTutorials).AddWithResize((object)key);
			}
			else
			{
				int size = seenTutorials._size + 1;
				seenTutorials._size = size;
				int num = default;
				items[num] = key;
			}
			DataManager.instance.AutoSave();
		}
	}

	private static List<RectTransform> Area(RectTransform area, Func<List<RectTransform>> auto)
	{
		if (area != null)
		{
			List<RectTransform> list = new List<RectTransform>();
			if (list != null)
			{
				list.Add(area);
				return list;
			}
		}
		else if (auto != null)
		{
			IntPtr invoke_impl = ((Delegate)auto).invoke_impl;
			IntPtr method = ((Delegate)auto).method;
			IntPtr method_code = ((Delegate)auto).method_code;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v79 @ rax_v6 (System.IntPtr) (should have been resolved before IL gen)");
		}
		return (List<RectTransform>)(object)new NullReferenceException();
	}

	private static List<RectTransform> GaugeRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.gaugeArea;
		}
		Func<List<RectTransform>> auto = AutoGaugeRects;
		return Area(area, auto);
	}

	private static List<RectTransform> AutoGaugeRects()
	{
		if (!(MassageGaugeUI.Instance != null))
		{
			return new List<RectTransform>();
		}
		if ((object)MassageGaugeUI.Instance != null)
		{
			return MassageGaugeUI.Instance.GetGaugeRects();
		}
		return (List<RectTransform>)(object)new NullReferenceException();
	}

	private static List<RectTransform> ArousalRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.arousalArea;
		}
		Func<List<RectTransform>> auto = _003C_003Ec._003C_003E9__98_0;
		if (_003C_003Ec._003C_003E9__98_0 == null)
		{
			auto = (_003C_003Ec._003C_003E9__98_0 = () =>
			{
				if (!(MassageGaugeUI.Instance != null))
				{
					return new List<RectTransform>();
				}
				MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
				List<RectTransform> list;
				if ((object)MassageGaugeUI.Instance != null)
				{
					list = new List<RectTransform>();
					if (!(massageGaugeUI.arousalGauge != null))
					{
						goto IL_0124;
					}
					if ((object)massageGaugeUI.arousalGauge != null)
					{
						Transform transform = massageGaugeUI.arousalGauge.transform;
						if (list != null)
						{
							bool flag = (object)transform == null;
							RectTransform rectTransform = null;
							if (!flag)
							{
								bool flag2 = (object)transform.GetType() != typeof(RectTransform);
								rectTransform = null;
								if (!flag2)
								{
									rectTransform = (RectTransform)transform;
								}
								if ((object)rectTransform == null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
									goto IL_0188;
								}
							}
							list.Add(rectTransform);
							goto IL_0124;
						}
					}
				}
				goto IL_0188;
				IL_0188:
				return (List<RectTransform>)(object)new NullReferenceException();
				IL_0124:
				return list;
			});
		}
		return Area(area, auto);
	}

	private static List<RectTransform> BondRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.bondArea;
		}
		Func<List<RectTransform>> auto = _003C_003Ec._003C_003E9__99_0;
		if (_003C_003Ec._003C_003E9__99_0 == null)
		{
			auto = (_003C_003Ec._003C_003E9__99_0 = () =>
			{
				if (!(MassageGaugeUI.Instance != null))
				{
					return new List<RectTransform>();
				}
				MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
				List<RectTransform> list;
				if ((object)MassageGaugeUI.Instance != null)
				{
					list = new List<RectTransform>();
					if (!(massageGaugeUI.affectionLevelText != null))
					{
						goto IL_00cb;
					}
					if ((object)massageGaugeUI.affectionLevelText != null)
					{
						RectTransform rectTransform = massageGaugeUI.affectionLevelText.rectTransform;
						if (list != null)
						{
							list.Add(rectTransform);
							goto IL_00cb;
						}
					}
				}
				goto IL_0173;
				IL_0173:
				return (List<RectTransform>)(object)new NullReferenceException();
				IL_00cb:
				if (!(massageGaugeUI.rageText != null))
				{
					goto IL_015a;
				}
				if ((object)massageGaugeUI.rageText != null)
				{
					RectTransform rectTransform2 = massageGaugeUI.rageText.rectTransform;
					if (list != null)
					{
						list.Add(rectTransform2);
						goto IL_015a;
					}
				}
				goto IL_0173;
				IL_015a:
				return list;
			});
		}
		return Area(area, auto);
	}

	private static List<RectTransform> SMRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.smArea;
		}
		Func<List<RectTransform>> auto = AutoSMRects;
		return Area(area, auto);
	}

	private static List<RectTransform> AutoSMRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
		if (uIManager != null)
		{
			if ((object)uIManager == null)
			{
				goto IL_013b;
			}
			RectTransform sRect = uIManager.SRect;
			if (sRect != null)
			{
				RectTransform sRect2 = uIManager.SRect;
				if (list == null)
				{
					goto IL_013b;
				}
				list.Add(sRect2);
			}
			RectTransform mRect = uIManager.MRect;
			if (mRect != null)
			{
				RectTransform mRect2 = uIManager.MRect;
				if (list == null)
				{
					goto IL_013b;
				}
				list.Add(mRect2);
			}
		}
		return list;
		IL_013b:
		return (List<RectTransform>)(object)new NullReferenceException();
	}

	private static string PickPart(string wanted, string except)
	{
		//IL_0161: Unknown result type (might be due to invalid IL or missing references)
		//IL_0166: Expected Obj, but got Unknown
		TargetManager[] array = UnityEngine.Object.FindObjectsByType<TargetManager>(FindObjectsSortMode.None);
		string text = null;
		string text2 = null;
		string text3 = null;
		while (true)
		{
			if ((nint)text3 < array.Length)
			{
				if ((nint)text2 >= array.Length)
				{
					break;
				}
				TargetManager targetManager = array[(object)text2];
				if (array[(object)text2].isActiveAndEnabled && targetManager.partKey != except)
				{
					if (!(targetManager.partKey != wanted))
					{
						return wanted;
					}
					if (text == null)
					{
						text = targetManager.partKey;
					}
				}
				text2++;
				text3 = text2;
				continue;
			}
			return text;
		}
		return (string)(object)new IndexOutOfRangeException();
	}

	private static List<RectTransform> ListRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.actionListArea;
		}
		Func<List<RectTransform>> auto = AutoListRects;
		return Area(area, auto);
	}

	private static List<RectTransform> AutoListRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		if (ActionListPanel.Instance != null)
		{
			if ((object)ActionListPanel.Instance != null)
			{
				if (!ActionListPanel.Instance.IsOpen)
				{
					goto IL_009b;
				}
				if ((object)ActionListPanel.Instance != null)
				{
					RectTransform contentRect = ActionListPanel.Instance.ContentRect;
					if (list != null)
					{
						list.Add(contentRect);
						goto IL_009b;
					}
				}
			}
			return (List<RectTransform>)(object)new NullReferenceException();
		}
		goto IL_009b;
		IL_009b:
		return list;
	}

	private static List<RectTransform> SlotRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.slotsArea;
		}
		Func<List<RectTransform>> auto = AutoSlotRects;
		return Area(area, auto);
	}

	private static List<RectTransform> AutoSlotRects()
	{
		if (!(ActionOrderManager.Instance != null))
		{
			return new List<RectTransform>();
		}
		if ((object)ActionOrderManager.Instance != null)
		{
			return ActionOrderManager.Instance.GetSlotRects();
		}
		return (List<RectTransform>)(object)new NullReferenceException();
	}

	private static List<RectTransform> ConfirmRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.confirmArea;
		}
		Func<List<RectTransform>> auto = AutoConfirmRects;
		return Area(area, auto);
	}

	private static List<RectTransform> AutoConfirmRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		if (ActionOrderManager.Instance != null)
		{
			if ((object)ActionOrderManager.Instance != null)
			{
				RectTransform confirmRect = ActionOrderManager.Instance.ConfirmRect;
				if (!(confirmRect != null))
				{
					goto IL_00ae;
				}
				if ((object)ActionOrderManager.Instance != null)
				{
					RectTransform confirmRect2 = ActionOrderManager.Instance.ConfirmRect;
					if (list != null)
					{
						list.Add(confirmRect2);
						goto IL_00ae;
					}
				}
			}
			return (List<RectTransform>)(object)new NullReferenceException();
		}
		goto IL_00ae;
		IL_00ae:
		return list;
	}

	private static List<RectTransform> ClothesRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.clothesArea;
		}
		Func<List<RectTransform>> auto = AutoClothesRects;
		return Area(area, auto);
	}

	private static List<RectTransform> AutoClothesRects()
	{
		OptionButtons optionButtons = UnityEngine.Object.FindFirstObjectByType<OptionButtons>();
		if (optionButtons != null)
		{
			if ((object)optionButtons != null)
			{
				return optionButtons.GetVisibleButtonRects();
			}
			return (List<RectTransform>)(object)new NullReferenceException();
		}
		return new List<RectTransform>();
	}

	private static List<RectTransform> NextRects()
	{
		RectTransform area;
		if (!(Instance != null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = Instance;
			if ((object)Instance == null)
			{
				return (List<RectTransform>)(object)new NullReferenceException();
			}
			area = massageTutorial.nextArea;
		}
		Func<List<RectTransform>> auto = AutoNextRects;
		return Area(area, auto);
	}

	private static List<RectTransform> AutoNextRects()
	{
		//IL_0052: Expected Obj, but got I4
		//IL_0140: Expected Obj, but got I4
		//IL_017b: Expected Obj, but got I4
		//IL_00c6: Expected Obj, but got I4
		//IL_023c: Expected Obj, but got I4
		List<RectTransform> list = new List<RectTransform>();
		UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
		object obj;
		UnityEngine.Object obj2;
		if (uIManager != null)
		{
			bool flag = (object)uIManager == null;
			obj = 0;
			obj2 = uIManager;
			if (flag)
			{
				goto IL_0206;
			}
			RectTransform nextRect = uIManager.NextRect;
			if (nextRect != null)
			{
				RectTransform nextRect2 = uIManager.NextRect;
				bool flag2 = list == null;
				obj = 0;
				obj2 = uIManager;
				if (flag2)
				{
					goto IL_0206;
				}
				list.Add(nextRect2);
			}
		}
		TimeGaugeUI timeGaugeUI = UnityEngine.Object.FindFirstObjectByType<TimeGaugeUI>();
		if (!(timeGaugeUI != null))
		{
			goto IL_0201;
		}
		bool flag3 = (object)timeGaugeUI == null;
		obj = 0;
		obj2 = timeGaugeUI;
		NullReferenceException ex;
		if (!flag3)
		{
			Transform transform = timeGaugeUI.transform;
			bool flag4 = list == null;
			obj = 0;
			obj2 = timeGaugeUI;
			if (!flag4)
			{
				bool flag5 = (object)transform == null;
				RectTransform rectTransform = null;
				if (!flag5)
				{
					bool flag6 = (object)transform.GetType() != typeof(RectTransform);
					rectTransform = null;
					if (!flag6)
					{
						rectTransform = (RectTransform)transform;
					}
					bool flag7 = (object)rectTransform == null;
					obj = 0;
					ex = (NullReferenceException)(object)transform;
					obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
					if (flag7)
					{
						goto IL_0260;
					}
				}
				list.Add(rectTransform);
				goto IL_0201;
			}
		}
		goto IL_0206;
		IL_0206:
		ex = new NullReferenceException();
		goto IL_0260;
		IL_0201:
		return list;
		IL_0260:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		List<RectTransform> result = default;
		return result;
	}

	private static List<RectTransform> PainRects()
	{
		//IL_0025: Expected I, but got Obj
		//IL_0087: Expected Obj, but got I
		nint num = (nint)typeof(_003C_003Ec);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ rcx_v3 (Il2CppClass<MassageTutorial+<>c>)+B8]");
		nint num2 = 0;
		bool flag = _003C_003Ec._003C_003E9__113_0 != null;
		List<RectTransform> result = (List<RectTransform>)num2;
		if (!flag)
		{
			Func<string, bool> func = (string p) =>
			{
				//IL_0051: Expected I4, but got Obj
				bool flag2 = PartCondition.Instance != null;
				if (!flag2)
				{
					return flag2;
				}
				if ((object)PartCondition.Instance == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				return PartCondition.Instance.IsInPain(p);
			};
			_003C_003Ec._003C_003E9__113_0 = func;
			List<RectTransform> list = default;
			result = list;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 90 Invalid \"Jump target not found in method: 0x180589560\"");
		return result;
	}

	private static List<RectTransform> StiffRects()
	{
		Func<string, bool> match = _003C_003Ec._003C_003E9__114_0;
		if (_003C_003Ec._003C_003E9__114_0 == null)
		{
			match = (_003C_003Ec._003C_003E9__114_0 = (string p) =>
			{
				//IL_0051: Expected I4, but got Obj
				bool flag = PartCondition.Instance != null;
				if (!flag)
				{
					return flag;
				}
				if ((object)PartCondition.Instance == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				return PartCondition.Instance.IsStiff(p);
			});
		}
		return PartRects(match);
	}

	private static List<RectTransform> PartRects(Func<string, bool> match)
	{
		//IL_0272: Unknown result type (might be due to invalid IL or missing references)
		//IL_0277: Expected Obj, but got Unknown
		List<RectTransform> list = new List<RectTransform>();
		TargetManager[] array = UnityEngine.Object.FindObjectsByType<TargetManager>(FindObjectsSortMode.None);
		bool flag = array == null;
		Behaviour behaviour = null;
		Behaviour behaviour2 = null;
		Behaviour item = null;
		if (flag)
		{
			goto IL_0289;
		}
		object obj = default;
		NullReferenceException ex;
		while (true)
		{
			if ((nint)behaviour2 < array.Length)
			{
				if ((nint)behaviour >= array.Length)
				{
					break;
				}
				TargetManager targetManager = array[(object)behaviour];
				bool flag2 = (object)array[(object)behaviour] == null;
				item = behaviour2;
				if (!flag2)
				{
					if (!array[(object)behaviour].isActiveAndEnabled)
					{
						goto IL_0269;
					}
					bool flag3 = match == null;
					item = array[(object)behaviour];
					if (!flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [match @ rcx (System.Func`2<System.String, System.Boolean>)+18] (should have been resolved before IL gen)");
						if (obj == null)
						{
							goto IL_0269;
						}
						Transform transform = array[(object)behaviour].transform;
						bool flag4 = list == null;
						item = array[(object)behaviour];
						if (!flag4)
						{
							bool flag5 = (object)transform == null;
							RectTransform rectTransform = null;
							if (!flag5)
							{
								bool flag6 = (object)transform.GetType() != typeof(RectTransform);
								rectTransform = null;
								if (!flag6)
								{
									rectTransform = (RectTransform)transform;
								}
								bool flag7 = (object)rectTransform == null;
								ex = (NullReferenceException)(object)transform;
								item = (Behaviour)(object)typeof(RectTransform);
								if (flag7)
								{
									goto IL_02e9;
								}
							}
							list.Add(rectTransform);
							RectTransform labelRect = array[(object)behaviour].LabelRect;
							if (labelRect != null)
							{
								RectTransform labelRect2 = array[(object)behaviour].LabelRect;
								list.Add(labelRect2);
							}
							goto IL_0269;
						}
					}
				}
				goto IL_0289;
			}
			return list;
			IL_0269:
			behaviour = (Behaviour)(behaviour + 1);
			behaviour2 = behaviour;
		}
		goto IL_02a7;
		IL_02e9:
		((List<RectTransform>)(object)ex).Add((RectTransform)(object)item);
		goto IL_02a7;
		IL_0289:
		ex = new NullReferenceException();
		goto IL_02e9;
		IL_02a7:
		return (List<RectTransform>)(object)new IndexOutOfRangeException();
	}

	private void BuildUI()
	{
		//IL_00fe: Expected VT, but got Obj
		//IL_01c1: Expected VT, but got Obj
		//IL_015c: Expected I, but got Obj
		//IL_016c: Expected Obj, but got I
		//IL_0254: Expected VT, but got Obj
		//IL_01ef: Expected I, but got Obj
		//IL_01ff: Expected Obj, but got I
		//IL_02e7: Expected VT, but got Obj
		//IL_0282: Expected I, but got Obj
		//IL_0292: Expected Obj, but got I
		//IL_037a: Expected VT, but got Obj
		//IL_0315: Expected I, but got Obj
		//IL_0325: Expected Obj, but got I
		//IL_03a8: Expected I, but got Obj
		//IL_03b8: Expected Obj, but got I
		//IL_04dc: Expected Obj, but got I
		//IL_06ca: Expected F4, but got I
		//IL_080b: Expected Obj, but got I4
		//IL_1d79: Unknown result type (might be due to invalid IL or missing references)
		//IL_1d7e: Expected Obj, but got Unknown
		//IL_1da9: Expected F4, but got VT
		//IL_1db2: Unknown result type (might be due to invalid IL or missing references)
		//IL_1db7: Expected VT, but got Unknown
		//IL_0832: Expected F4, but got I4
		//IL_0843: Expected Obj, but got VT
		//IL_0882: Expected F4, but got I4
		//IL_0893: Expected Obj, but got VT
		//IL_08c5: Expected F4, but got I4
		//IL_08d6: Expected Obj, but got VT
		//IL_0921: Expected F4, but got I4
		//IL_0932: Expected Obj, but got VT
		//IL_0962: Expected F4, but got I4
		//IL_0973: Expected Obj, but got VT
		//IL_09a1: Expected F4, but got I4
		//IL_09b2: Expected Obj, but got VT
		//IL_09c2: Expected Obj, but got I
		//IL_09e5: Expected Obj, but got I
		//IL_09fa: Expected Obj, but got I
		//IL_0a14: Expected Obj, but got I
		//IL_0a1d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0a22: Expected Obj, but got Unknown
		//IL_0a43: Expected Obj, but got I4
		//IL_0a5a: Unknown result type (might be due to invalid IL or missing references)
		//IL_0a5f: Expected VT, but got Unknown
		//IL_0a9a: Expected F4, but got I4
		//IL_0aa3: Expected F4, but got I4
		//IL_0abd: Expected Obj, but got VT
		//IL_1ded: Expected I, but got Obj
		//IL_1e0d: Expected F4, but got I
		//IL_1e25: Expected F4, but got I4
		//IL_1e36: Expected Obj, but got I
		//IL_1e3e: Expected Obj, but got VT
		//IL_1e7a: Expected I, but got Obj
		//IL_1e9a: Expected F4, but got I
		//IL_0b10: Expected F4, but got VT
		//IL_0b5d: Expected F4, but got VT
		//IL_0b6c: Expected Obj, but got I
		//IL_0bb9: Expected F4, but got VT
		//IL_0bcd: Expected Obj, but got I
		//IL_0c1b: Expected F4, but got VT
		//IL_0c24: Unknown result type (might be due to invalid IL or missing references)
		//IL_0c29: Expected VT, but got Unknown
		//IL_0caa: Expected Obj, but got I4
		//IL_0d14: Expected Obj, but got I4
		//IL_0d68: Expected F4, but got VT
		//IL_0d71: Unknown result type (might be due to invalid IL or missing references)
		//IL_0d76: Expected VT, but got Unknown
		//IL_0f7e: Expected Obj, but got I
		//IL_0fe0: Expected Obj, but got I
		//IL_10b4: Expected Obj, but got I4
		//IL_10bd: Expected Obj, but got I4
		//IL_11b7: Expected Obj, but got I
		//IL_120c: Expected Obj, but got I4
		//IL_125f: Expected VT, but got Obj
		//IL_127a: Expected F4, but got VT
		//IL_1356: Expected VT, but got Obj
		//IL_12d7: Expected I, but got Obj
		//IL_12e7: Expected Obj, but got I
		//IL_1308: Expected F4, but got VT
		//IL_1423: Expected F4, but got VT
		//IL_1384: Expected I, but got Obj
		//IL_1394: Expected Obj, but got I
		//IL_13b5: Expected F4, but got VT
		//IL_1480: Expected F4, but got VT
		//IL_14f2: Expected F4, but got VT
		//IL_150a: Expected Obj, but got I
		//IL_157d: Unknown result type (might be due to invalid IL or missing references)
		//IL_1582: Expected VT, but got Unknown
		//IL_15d4: Expected F4, but got VT
		//IL_15dd: Unknown result type (might be due to invalid IL or missing references)
		//IL_15e2: Expected VT, but got Unknown
		//IL_15f2: Expected F4, but got I
		//IL_1602: Expected Obj, but got I
		//IL_167b: Expected I4, but got VT
		//IL_168d: Expected Obj, but got I4
		//IL_16a3: Expected I, but got Obj
		//IL_16b3: Expected Obj, but got I
		//IL_16d6: Expected I4, but got VT
		//IL_16df: Expected Obj, but got I4
		//IL_171d: Expected I4, but got VT
		//IL_175e: Expected I4, but got VT
		//IL_1764: Expected Obj, but got I
		//IL_17b8: Expected Obj, but got I
		//IL_1847: Expected F4, but got VT
		//IL_1850: Unknown result type (might be due to invalid IL or missing references)
		//IL_1855: Expected VT, but got Unknown
		//IL_18a6: Expected I4, but got VT
		//IL_18b8: Expected Obj, but got I4
		//IL_18ea: Expected F4, but got VT
		//IL_18f3: Unknown result type (might be due to invalid IL or missing references)
		//IL_18f8: Expected VT, but got Unknown
		//IL_1908: Expected F4, but got I
		//IL_1918: Expected Obj, but got I
		//IL_198a: Expected Obj, but got VT
		//IL_19d4: Expected Obj, but got VT
		//IL_1a15: Expected Obj, but got I
		//IL_1a1d: Expected Obj, but got VT
		//IL_1a4b: Expected F4, but got VT
		//IL_1a54: Unknown result type (might be due to invalid IL or missing references)
		//IL_1a59: Expected VT, but got Unknown
		//IL_1ab3: Expected I4, but got VT
		//IL_1ac5: Expected Obj, but got I4
		//IL_1af6: Unknown result type (might be due to invalid IL or missing references)
		//IL_1afb: Expected VT, but got Unknown
		//IL_1b5c: Unknown result type (might be due to invalid IL or missing references)
		//IL_1b61: Expected VT, but got Unknown
		//IL_1b72: Expected VT, but got I4
		if (!(root == null))
		{
			return;
		}
		UnityEngine.Object obj3;
		UnityEngine.Object obj;
		UnityEngine.Object obj2;
		Type[] array;
		if (ActionOrderManager.Instance != null)
		{
			bool flag = (object)ActionOrderManager.Instance == null;
			obj = null;
			array = null;
			obj2 = ActionOrderManager.Instance;
			if (flag)
			{
				goto IL_1b81;
			}
			Canvas componentInParent = ActionOrderManager.Instance.GetComponentInParent<Canvas>(includeInactive: true);
			obj3 = componentInParent;
		}
		else
		{
			obj3 = null;
		}
		if (obj3 != null)
		{
			bool flag2 = (object)obj3 == null;
			obj = null;
			array = null;
			obj2 = obj3;
			if (flag2)
			{
				goto IL_1b81;
			}
			Canvas rootCanvas = ((Canvas)obj3).rootCanvas;
			obj3 = rootCanvas;
		}
		Type[] array2 = new Type[5];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag3 = array2 == null;
		obj = null;
		array = null;
		obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
		GameObject gameObject;
		CanvasScaler component2;
		Vector2 vector = default;
		float matchWidthOrHeight;
		float num6;
		bool flag10;
		if (!flag3)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1242 @ rdx_v173 (Il2CppClass<System.Type[]>)+40]");
				obj = (UnityEngine.Object)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj4 = default;
				bool flag4 = obj4 == null;
				array = null;
				obj2 = (UnityEngine.Object)(object)typeFromHandle;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array2[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Canvas));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1504 @ rdx_v171 (Il2CppClass<System.Type[]>)+40]");
				object obj5 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj6 = default;
				bool flag5 = obj6 == null;
				array = null;
				Type type2 = typeFromHandle2;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array2[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasScaler));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1592 @ rdx_v169 (Il2CppClass<System.Type[]>)+40]");
				object obj7 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj8 = default;
				bool flag6 = obj8 == null;
				array = null;
				Type type4 = typeFromHandle3;
				if (flag6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type5 = default;
					throw type5;
				}
			}
			array2[2] = typeFromHandle3;
			Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(GraphicRaycaster));
			if ((object)typeFromHandle4 != null)
			{
				nint num4 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1677 @ rdx_v167 (Il2CppClass<System.Type[]>)+40]");
				object obj9 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj10 = default;
				bool flag7 = obj10 == null;
				array = null;
				Type type6 = typeFromHandle4;
				if (flag7)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type7 = default;
					throw type7;
				}
			}
			array2[3] = typeFromHandle4;
			Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
			if ((object)typeFromHandle5 != null)
			{
				nint num5 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1835 @ rdx_v165 (Il2CppClass<System.Type[]>)+40]");
				object obj11 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj12 = default;
				bool flag8 = obj12 == null;
				array = null;
				Type type8 = typeFromHandle5;
				if (flag8)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type9 = default;
					throw type9;
				}
			}
			array2[4] = typeFromHandle5;
			gameObject = new GameObject("MassageTutorial", array2);
			bool flag9 = (object)gameObject == null;
			flag10 = false;
			obj = (UnityEngine.Object)(object)"MassageTutorial";
			array = array2;
			obj2 = gameObject;
			if (!flag9)
			{
				Transform transform = gameObject.transform;
				bool flag11 = (object)transform == null;
				flag10 = false;
				obj = null;
				array = array2;
				obj2 = gameObject;
				if (!flag11)
				{
					transform.SetParent(null, worldPositionStays: false);
					Canvas component = gameObject.GetComponent<Canvas>();
					bool flag12 = (object)component == null;
					flag10 = false;
					obj = (UnityEngine.Object)0;
					array = null;
					obj2 = gameObject;
					if (!flag12)
					{
						component.renderMode = RenderMode.ScreenSpaceOverlay;
						component.sortingOrder = 1000;
						component2 = gameObject.GetComponent<CanvasScaler>();
						CanvasScaler canvasScaler;
						if (obj3 != null)
						{
							bool flag13 = (object)obj3 == null;
							flag10 = false;
							obj = null;
							array = null;
							obj2 = obj3;
							if (flag13)
							{
								goto IL_1b81;
							}
							CanvasScaler component3 = ((Component)obj3).GetComponent<CanvasScaler>();
							canvasScaler = component3;
						}
						else
						{
							canvasScaler = null;
						}
						if (!(canvasScaler != null))
						{
							bool flag14 = (object)component2 == null;
							flag10 = false;
							obj = null;
							array = null;
							obj2 = canvasScaler;
							if (!flag14)
							{
								component2.m_UiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
								component2.referenceResolution = vector;
								matchWidthOrHeight = 0.5f;
								num6 = 1080f;
								array = null;
								goto IL_1cab;
							}
						}
						else
						{
							bool flag15 = (object)canvasScaler == null;
							flag10 = false;
							obj = null;
							array = null;
							obj2 = canvasScaler;
							if (!flag15)
							{
								bool flag16 = (object)component2 == null;
								flag10 = false;
								obj = null;
								array = null;
								obj2 = canvasScaler;
								if (!flag16)
								{
									component2.m_UiScaleMode = canvasScaler.m_UiScaleMode;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v452 @ rbx_v24 (UnityEngine.UI.CanvasScaler)+30]");
									num6 = 0f;
									component2.referenceResolution = vector;
									component2.m_ScreenMatchMode = canvasScaler.m_ScreenMatchMode;
									matchWidthOrHeight = canvasScaler.m_MatchWidthOrHeight;
									array = null;
									goto IL_1cab;
								}
							}
						}
					}
				}
			}
		}
		goto IL_1b81;
		IL_1f09:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		throw new IndexOutOfRangeException();
		IL_1b81:
		throw new NullReferenceException();
		IL_0a51:
		object obj13 = default;
		Color color = (Color)(obj13 - 80);
		_ = 0;
		Image image = CreateImage(root, "Blocker", color, raycast: true);
		bool flag17 = (object)image == null;
		matchWidthOrHeight = 0f;
		num6 = 0f;
		flag10 = true;
		obj = (UnityEngine.Object)(object)"Blocker";
		array = (Type[])color;
		obj2 = root;
		if (!flag17)
		{
			RectTransform rectTransform = image.rectTransform;
			nint num7 = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v630 @ rcx_v86 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num8 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v519 @ rdx_v70 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
			num6 = 0f;
			bool flag18 = (object)rectTransform == null;
			matchWidthOrHeight = 0f;
			flag10 = true;
			obj = (UnityEngine.Object)num8;
			array = (Type[])color;
			obj2 = (UnityEngine.Object)(object)typeof(Vector2);
			if (!flag18)
			{
				rectTransform.anchorMin = vector;
				rectTransform.anchorMax = vector;
				nint num9 = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2306 @ rax_v100 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				nint num10 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2307 @ rcx_v91 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				num6 = 0f;
				rectTransform.offsetMax = vector;
				rectTransform.offsetMin = vector;
				GameObject gameObject2 = image.gameObject;
				bool flag19 = (object)gameObject2 == null;
				matchWidthOrHeight = (float)vector;
				flag10 = true;
				obj = null;
				array = null;
				obj2 = image;
				if (!flag19)
				{
					Button button = gameObject2.AddComponent<Button>();
					bool flag20 = (object)button == null;
					matchWidthOrHeight = (float)vector;
					flag10 = true;
					obj = (UnityEngine.Object)0;
					array = null;
					obj2 = gameObject2;
					if (!flag20)
					{
						UnityAction unityAction = () =>
						{
							clicked = true;
						};
						bool flag21 = button.onClick == null;
						matchWidthOrHeight = (float)vector;
						flag10 = false;
						obj = this;
						array = (Type[])0;
						obj2 = (UnityEngine.Object)(object)unityAction;
						if (!flag21)
						{
							button.onClick.AddListener(unityAction);
							GameObject gameObject3 = image.gameObject;
							blocker = gameObject3;
							matchWidthOrHeight = (float)frameColor;
							Color color2 = (Color)(obj13 - 80);
							_ = frameColor;
							Image image2 = (frameImage = CreateImage(root, "Frame", color2, raycast: false));
							RoundedSprite.Apply(frameImage, 18f, ringOnly: true);
							bool flag22 = (object)frameImage == null;
							num6 = 18f;
							flag10 = false;
							obj = image2;
							array = (Type[])1;
							obj2 = frameImage;
							if (!flag22)
							{
								RectTransform rectTransform2 = (frame = frameImage.rectTransform);
								bool flag23 = (object)frame == null;
								num6 = 18f;
								flag10 = false;
								obj = rectTransform2;
								array = (Type[])1;
								obj2 = frame;
								if (!flag23)
								{
									frame.pivot = vector;
									frame.anchorMax = vector;
									frame.anchorMin = vector;
									matchWidthOrHeight = (float)cardColor;
									Color color3 = (Color)(obj13 - 80);
									_ = cardColor;
									Image image3 = CreateImage(root, "Card", color3, raycast: true);
									RoundedSprite.Apply(image3, 22f);
									bool flag24 = (object)image3 == null;
									num6 = 22f;
									flag10 = false;
									obj = (UnityEngine.Object)(object)"Card";
									array = null;
									obj2 = image3;
									if (!flag24)
									{
										RectTransform rectTransform3 = (card = image3.rectTransform);
										bool flag25 = (object)card == null;
										num6 = 22f;
										flag10 = false;
										obj = rectTransform3;
										array = null;
										obj2 = card;
										if (!flag25)
										{
											card.pivot = vector;
											card.anchorMax = vector;
											card.anchorMin = vector;
											GameObject gameObject4 = image3.gameObject;
											bool flag26 = (object)gameObject4 == null;
											num6 = 22f;
											flag10 = false;
											obj = null;
											array = null;
											obj2 = image3;
											if (!flag26)
											{
												CanvasGroup canvasGroup = gameObject4.AddComponent<CanvasGroup>();
												cardGroup = canvasGroup;
												GameObject gameObject5 = image3.gameObject;
												bool flag27 = (object)gameObject5 == null;
												num6 = 22f;
												flag10 = false;
												obj = null;
												array = null;
												obj2 = image3;
												if (!flag27)
												{
													Button button2 = gameObject5.AddComponent<Button>();
													bool flag28 = (object)button2 == null;
													num6 = 22f;
													flag10 = false;
													obj = (UnityEngine.Object)0;
													array = null;
													obj2 = gameObject5;
													if (!flag28)
													{
														UnityAction unityAction2 = () =>
														{
															clicked = true;
														};
														bool flag29 = button2.onClick == null;
														num6 = 22f;
														flag10 = false;
														obj = this;
														array = (Type[])0;
														obj2 = (UnityEngine.Object)(object)unityAction2;
														if (!flag29)
														{
															button2.onClick.AddListener(unityAction2);
															GameObject gameObject6 = image3.gameObject;
															bool flag30 = (object)gameObject6 == null;
															num6 = 22f;
															flag10 = false;
															obj = null;
															array = null;
															obj2 = image3;
															if (!flag30)
															{
																VerticalLayoutGroup verticalLayoutGroup = gameObject6.AddComponent<VerticalLayoutGroup>();
																int num11 = default;
																RectOffset rectOffset = new RectOffset(32, 32, 26, num11);
																bool flag31 = (object)verticalLayoutGroup == null;
																num6 = 22f;
																flag10 = true;
																obj = (UnityEngine.Object)32;
																array = (Type[])32;
																obj2 = (UnityEngine.Object)(object)rectOffset;
																if (!flag31)
																{
																	verticalLayoutGroup.padding = rectOffset;
																	verticalLayoutGroup.spacing = 12f;
																	verticalLayoutGroup.childControlHeight = true;
																	verticalLayoutGroup.childControlWidth = true;
																	verticalLayoutGroup.childForceExpandWidth = true;
																	verticalLayoutGroup.childForceExpandHeight = false;
																	GameObject gameObject7 = image3.gameObject;
																	bool flag32 = (object)gameObject7 == null;
																	num6 = 12f;
																	flag10 = true;
																	obj = null;
																	array = null;
																	obj2 = image3;
																	if (!flag32)
																	{
																		ContentSizeFitter contentSizeFitter = gameObject7.AddComponent<ContentSizeFitter>();
																		bool flag33 = (object)contentSizeFitter == null;
																		num6 = 12f;
																		flag10 = true;
																		obj = (UnityEngine.Object)0;
																		array = null;
																		obj2 = gameObject7;
																		if (!flag33)
																		{
																			contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
																			bool flag34 = (object)card == null;
																			num6 = 12f;
																			flag10 = true;
																			obj = (UnityEngine.Object)2;
																			array = null;
																			obj2 = card;
																			if (!flag34)
																			{
																				card.sizeDelta = vector;
																				Type[] array3 = new Type[2];
																				Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																				bool flag35 = array3 == null;
																				matchWidthOrHeight = (float)vector;
																				num6 = 12f;
																				flag10 = true;
																				obj = null;
																				array = null;
																				obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
																				if (!flag35)
																				{
																					if ((object)typeFromHandle6 != null)
																					{
																						nint num12 = (nint)array3;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2420 @ rdx_v156 (Il2CppClass<System.Type[]>)+40]");
																						object obj14 = 0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																						object obj15 = default;
																						bool flag36 = obj15 == null;
																						matchWidthOrHeight = (float)vector;
																						num6 = 12f;
																						flag10 = true;
																						array = null;
																						Type type10 = typeFromHandle6;
																						if (flag36)
																						{
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																							Type type11 = default;
																							throw type11;
																						}
																					}
																					array3[0] = typeFromHandle6;
																					Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(HorizontalLayoutGroup));
																					if ((object)typeFromHandle7 != null)
																					{
																						nint num13 = (nint)array3;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2448 @ rdx_v154 (Il2CppClass<System.Type[]>)+40]");
																						object obj16 = 0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																						object obj17 = default;
																						bool flag37 = obj17 == null;
																						matchWidthOrHeight = (float)vector;
																						num6 = 12f;
																						flag10 = true;
																						array = null;
																						Type type12 = typeFromHandle7;
																						if (flag37)
																						{
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																							Transform transform2 = default;
																							throw transform2;
																						}
																					}
																					array3[1] = typeFromHandle7;
																					GameObject gameObject8 = new GameObject("Top", array3);
																					bool flag38 = (object)gameObject8 == null;
																					matchWidthOrHeight = (float)vector;
																					num6 = 12f;
																					flag10 = false;
																					obj = (UnityEngine.Object)(object)"Top";
																					array = array3;
																					obj2 = gameObject8;
																					if (!flag38)
																					{
																						Transform transform3 = gameObject8.transform;
																						bool flag39 = (object)transform3 == null;
																						matchWidthOrHeight = (float)vector;
																						num6 = 12f;
																						flag10 = false;
																						obj = null;
																						array = array3;
																						obj2 = gameObject8;
																						if (!flag39)
																						{
																							transform3.SetParent(card, worldPositionStays: false);
																							HorizontalLayoutGroup component4 = gameObject8.GetComponent<HorizontalLayoutGroup>();
																							bool flag40 = (object)component4 == null;
																							matchWidthOrHeight = (float)vector;
																							num6 = 12f;
																							flag10 = false;
																							obj = (UnityEngine.Object)0;
																							array = null;
																							obj2 = gameObject8;
																							if (!flag40)
																							{
																								component4.childControlHeight = true;
																								component4.childControlWidth = true;
																								component4.childForceExpandWidth = true;
																								component4.childForceExpandHeight = false;
																								Transform parent = gameObject8.transform;
																								Color color4 = (Color)(obj13 - 80);
																								_ = accentColor;
																								Text text = CreateText(parent, "Step", hintSize, color4, (TextAnchor)num11);
																								stepText = text;
																								Transform parent2 = gameObject8.transform;
																								matchWidthOrHeight = (float)bodyColor;
																								Color color5 = (Color)(obj13 - 80);
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C4]");
																								num6 = 0f;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C8]");
																								object obj18 = 0;
																								_ = bodyColor;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C4]");
																								_ = 0;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C8]");
																								_ = 0;
																								_ = 1057803469;
																								Text text2 = (skipText = CreateText(parent2, "Skip", hintSize, color5, (TextAnchor)num11));
																								obj2 = skipText;
																								bool flag41 = (object)skipText == null;
																								flag10 = (byte)(int)color5 != 0;
																								obj = text2;
																								array = (Type[])hintSize;
																								if (!flag41)
																								{
																									nint num14 = (nint)obj2;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2499 @ r8_v68 (Il2CppClass<UnityEngine.Object>)+2D0]");
																									array = (Type[])0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2499 @ r8_v68 (Il2CppClass<UnityEngine.Object>)+2C8] (should have been resolved before IL gen)");
																									bool flag42 = (object)skipText == null;
																									flag10 = (byte)(int)color5 != 0;
																									obj = (UnityEngine.Object)1;
																									obj2 = skipText;
																									if (!flag42)
																									{
																										GameObject gameObject9 = skipText.gameObject;
																										bool flag43 = (object)gameObject9 == null;
																										flag10 = (byte)(int)color5 != 0;
																										obj = null;
																										obj2 = skipText;
																										if (!flag43)
																										{
																											Button button3 = gameObject9.AddComponent<Button>();
																											bool flag44 = (object)button3 == null;
																											flag10 = (byte)(int)color5 != 0;
																											obj = (UnityEngine.Object)0;
																											obj2 = gameObject9;
																											if (!flag44)
																											{
																												UnityAction unityAction3 = () =>
																												{
																													skipRequested = true;
																												};
																												bool flag45 = button3.onClick == null;
																												flag10 = false;
																												obj = this;
																												array = (Type[])0;
																												obj2 = (UnityEngine.Object)(object)unityAction3;
																												if (!flag45)
																												{
																													button3.onClick.AddListener(unityAction3);
																													bool flag46 = (object)skipText == null;
																													flag10 = false;
																													obj = (UnityEngine.Object)(object)unityAction3;
																													array = null;
																													obj2 = skipText;
																													if (!flag46)
																													{
																														GameObject gameObject10 = skipText.gameObject;
																														skipButton = gameObject10;
																														matchWidthOrHeight = (float)titleColor;
																														Color color6 = (Color)(obj13 - 80);
																														_ = titleColor;
																														Text text3 = (titleText = CreateText(card, "Title", titleSize, color6, (TextAnchor)num11));
																														bool flag47 = (object)titleText == null;
																														flag10 = (byte)(int)color6 != 0;
																														obj = text3;
																														array = (Type[])titleSize;
																														obj2 = titleText;
																														if (!flag47)
																														{
																															titleText.fontStyle = FontStyle.Bold;
																															matchWidthOrHeight = (float)titleColor;
																															Color color7 = (Color)(obj13 - 80);
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+B4]");
																															num6 = 0f;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+B8]");
																															obj18 = 0;
																															_ = titleColor;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+B4]");
																															_ = 0;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+B8]");
																															_ = 0;
																															_ = 1048576000;
																															Image image4 = CreateImage(card, "Line", color7, raycast: false);
																															bool flag48 = (object)image4 == null;
																															flag10 = false;
																															obj = (UnityEngine.Object)(object)"Line";
																															array = (Type[])color7;
																															obj2 = card;
																															if (!flag48)
																															{
																																GameObject gameObject11 = image4.gameObject;
																																bool flag49 = (object)gameObject11 == null;
																																flag10 = false;
																																obj = null;
																																array = (Type[])color7;
																																obj2 = image4;
																																if (!flag49)
																																{
																																	LayoutElement layoutElement = gameObject11.AddComponent<LayoutElement>();
																																	bool flag50 = (object)layoutElement == null;
																																	flag10 = false;
																																	obj = (UnityEngine.Object)0;
																																	array = (Type[])color7;
																																	obj2 = gameObject11;
																																	if (!flag50)
																																	{
																																		layoutElement.preferredHeight = 2f;
																																		matchWidthOrHeight = (float)bodyColor;
																																		Color color8 = (Color)(obj13 - 80);
																																		_ = bodyColor;
																																		Text text4 = (bodyText = CreateText(card, "Body", bodySize, color8, (TextAnchor)num11));
																																		bool flag51 = (object)bodyText == null;
																																		num6 = 2f;
																																		flag10 = (byte)(int)color8 != 0;
																																		obj = text4;
																																		array = (Type[])bodySize;
																																		obj2 = bodyText;
																																		if (!flag51)
																																		{
																																			bodyText.lineSpacing = 1.15f;
																																			Color color9 = (Color)(obj13 - 80);
																																			_ = bodyColor;
																																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C4]");
																																			_ = 0;
																																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C8]");
																																			_ = 0;
																																			_ = 1058642330;
																																			Text text5 = CreateText(card, "Hint", hintSize, color9, (TextAnchor)num11);
																																			hintText = text5;
																																			Rect h = (Rect)(obj13 - 80);
																																			_ = 0;
																																			hole = (Rect)0;
																																			ApplyHole(h);
																																			return;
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
						}
					}
				}
			}
		}
		goto IL_1b81;
		IL_1cab:
		component2.m_MatchWidthOrHeight = matchWidthOrHeight;
		Transform transform4 = gameObject.transform;
		Transform transform7;
		NullReferenceException ex;
		Transform typeFromHandle8;
		if ((object)transform4 == null)
		{
			root = null;
		}
		else
		{
			bool flag52 = (object)transform4.GetType() != typeof(RectTransform);
			Transform transform5 = null;
			if (!flag52)
			{
				transform5 = transform4;
			}
			bool flag53 = (object)transform5 == null;
			flag10 = false;
			typeFromHandle8 = (Transform)(object)typeof(RectTransform);
			if (flag53)
			{
				goto IL_1f09;
			}
			root = (RectTransform)transform5;
			bool flag54 = (object)transform4.GetType() != typeof(RectTransform);
			Transform transform6 = null;
			if (!flag54)
			{
				transform6 = transform4;
			}
			bool flag55 = (object)transform6 == null;
			flag10 = false;
			ex = (NullReferenceException)(object)transform4;
			transform7 = (Transform)(object)typeof(RectTransform);
			if (flag55)
			{
				goto IL_1f19;
			}
		}
		CanvasGroup canvasGroup2 = (rootGroup = gameObject.GetComponent<CanvasGroup>());
		bool flag56 = (object)rootGroup == null;
		flag10 = false;
		obj = canvasGroup2;
		obj2 = rootGroup;
		if (flag56)
		{
			goto IL_1b81;
		}
		rootGroup.alpha = 0f;
		bool flag57 = false;
		CanvasScaler canvasScaler2 = null;
		object obj19 = 0;
		object arg = default;
		while (true)
		{
			object obj20 = obj13 + 32;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string text6 = $"Dim{arg}";
			matchWidthOrHeight = (float)dimColor;
			Color color10 = (Color)(obj13 - 80);
			_ = dimColor;
			Image image5 = CreateImage(root, text6, color10, raycast: true);
			RectTransform[] array4 = dims;
			bool flag58 = (object)image5 == null;
			num6 = 0f;
			flag10 = true;
			array = (Type[])color10;
			transform7 = root;
			if (flag58)
			{
				break;
			}
			RectTransform rectTransform4 = image5.rectTransform;
			bool flag59 = dims == null;
			num6 = 0f;
			flag10 = true;
			array = (Type[])color10;
			transform7 = (Transform)(object)image5;
			if (flag59)
			{
				break;
			}
			bool flag60 = (nint)canvasScaler2 >= array4.Length;
			num6 = 0f;
			flag10 = true;
			array = (Type[])color10;
			transform7 = (Transform)(object)canvasScaler2;
			if (!flag60)
			{
				array4[(object)canvasScaler2] = rectTransform4;
				transform7 = (Transform)(object)dims;
				bool flag61 = dims == null;
				num6 = 0f;
				flag10 = true;
				array = (Type[])color10;
				if (flag61)
				{
					break;
				}
				CanvasScaler canvasScaler3 = canvasScaler2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+18]");
				bool flag62 = (nint)canvasScaler3 >= 0;
				num6 = 0f;
				flag10 = true;
				array = (Type[])color10;
				if (!flag62)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					bool flag63 = (nint)0 == 0;
					num6 = 0f;
					flag10 = true;
					array = (Type[])color10;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					transform7 = (Transform)0;
					if (flag63)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					((RectTransform)0).pivot = vector;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					((RectTransform)0).anchorMax = vector;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					((RectTransform)0).anchorMin = vector;
					canvasScaler2 = (CanvasScaler)(canvasScaler2 + 1);
					bool flag64 = (nint)canvasScaler2 < 4;
					flag57 = true;
					obj19 = 0;
					if (flag64)
					{
						continue;
					}
					goto IL_0a51;
				}
			}
			throw new IndexOutOfRangeException();
		}
		ex = new NullReferenceException();
		goto IL_1f19;
		IL_1f19:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		typeFromHandle8 = transform7;
		goto IL_1f09;
	}

	private void ShowCard(int step, int total, string newTitleKey, string newBodyKey, bool interactive)
	{
		titleKey = newTitleKey;
		string text = default;
		bodyKey = text;
		bool flag = default;
		interactiveHint = flag;
		string text2;
		if (step > 0 && total > 0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			object arg2 = default;
			text2 = $"{arg} / {arg2}";
		}
		else
		{
			text2 = "";
		}
		stepLabel = text2;
		skipButton.SetActive(guideRunning);
		ApplyTexts();
		cardGroup.alpha = 0f;
		LayoutRebuilder.ForceRebuildLayoutImmediate(card);
		StopCoroutine("CardInRoutine");
		Coroutine coroutine = StartCoroutine("CardInRoutine");
	}

	private void ApplyTexts()
	{
		//IL_005c: Expected Obj, but got I4
		//IL_0065: Expected Obj, but got I4
		//IL_0073: Expected I, but got Obj
		//IL_00b8: Expected Obj, but got I
		//IL_00da: Expected Obj, but got I4
		//IL_00e4: Expected I, but got Obj
		//IL_013d: Expected Obj, but got I
		//IL_015f: Expected Obj, but got I4
		//IL_01c2: Expected Obj, but got I
		//IL_01e4: Expected Obj, but got I4
		//IL_0323: Expected Obj, but got I4
		//IL_0336: Expected Obj, but got I4
		//IL_0247: Expected Obj, but got I
		//IL_0269: Expected Obj, but got I4
		//IL_02cc: Expected Obj, but got I
		//IL_02ee: Expected Obj, but got I4
		//IL_03fa: Expected I, but got Obj
		//IL_0421: Expected Obj, but got I
		//IL_0431: Expected Obj, but got I
		//IL_0367: Expected Obj, but got I4
		//IL_0477: Expected I, but got Obj
		//IL_03e6: Unknown result type (might be due to invalid IL or missing references)
		//IL_03eb: Expected Obj, but got Unknown
		//IL_039b: Expected Obj, but got I4
		//IL_03a3: Expected I, but got Obj
		//IL_048d: Expected I, but got Obj
		//IL_049d: Expected Obj, but got I
		//IL_0513: Expected I, but got Obj
		//IL_03d8: Expected Obj, but got I4
		//IL_04f6: Expected Obj, but got I4
		//IL_04fb: Expected I, but got Obj
		//IL_0520: Expected I, but got Obj
		//IL_0530: Expected Obj, but got I
		//IL_05a6: Expected I, but got Obj
		//IL_0589: Expected Obj, but got I4
		//IL_058e: Expected I, but got Obj
		//IL_05b3: Expected I, but got Obj
		//IL_05c3: Expected Obj, but got I
		//IL_0658: Expected I, but got Obj
		//IL_062e: Expected Obj, but got I4
		//IL_0637: Expected I, but got Obj
		//IL_068c: Expected I, but got Obj
		//IL_069c: Expected Obj, but got I
		//IL_06c6: Expected I, but got Obj
		//IL_0700: Expected Obj, but got I
		if (!(root != null))
		{
			return;
		}
		Font currentFont = LanguageManager.GetCurrentFont();
		Text[] array = new Text[5];
		bool flag = array == null;
		UnityEngine.Object obj = (UnityEngine.Object)5;
		object obj2 = 0;
		nint num = (nint)typeof(Text[]);
		if (!flag)
		{
			if ((object)stepText != null)
			{
				object obj3 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v384 @ rdx_v55+40]");
				obj = (UnityEngine.Object)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj4 = default;
				bool flag2 = obj4 == null;
				obj2 = 0;
				num = (nint)stepText;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text text = default;
					throw text;
				}
			}
			array[0] = stepText;
			if ((object)titleText != null)
			{
				object obj5 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v571 @ rdx_v53+40]");
				object obj6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj7 = default;
				bool flag3 = obj7 == null;
				obj2 = 0;
				Text text2 = titleText;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text text3 = default;
					throw text3;
				}
			}
			array[1] = titleText;
			if ((object)bodyText != null)
			{
				object obj8 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v643 @ rdx_v51+40]");
				object obj9 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj10 = default;
				bool flag4 = obj10 == null;
				obj2 = 0;
				Text text4 = bodyText;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text text5 = default;
					throw text5;
				}
			}
			array[2] = bodyText;
			if ((object)hintText != null)
			{
				object obj11 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v715 @ rdx_v49+40]");
				object obj12 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj13 = default;
				bool flag5 = obj13 == null;
				obj2 = 0;
				Text text6 = hintText;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text text7 = default;
					throw text7;
				}
			}
			array[3] = hintText;
			if ((object)skipText != null)
			{
				object obj14 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v787 @ rdx_v47+40]");
				object obj15 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj16 = default;
				bool flag6 = obj16 == null;
				obj2 = 0;
				Text text8 = skipText;
				if (flag6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj17 = default;
					throw obj17;
				}
			}
			array[4] = skipText;
			object obj18 = 0;
			obj = skipText;
			obj2 = 0;
			Color color3 = default;
			while (true)
			{
				if ((nint)obj18 < array.Length)
				{
					bool flag7 = currentFont != null;
					bool flag8 = !flag7;
					obj = null;
					obj2 = 0;
					if (!flag8)
					{
						bool flag9 = (object)array[obj18] == null;
						obj = null;
						obj2 = 0;
						num = (nint)currentFont;
						if (flag9)
						{
							break;
						}
						array[obj18].font = currentFont;
						obj = currentFont;
						obj2 = 0;
					}
					obj18++;
					continue;
				}
				num = (nint)stepText;
				if ((object)stepText == null)
				{
					break;
				}
				object obj19 = num;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v871 @ r8_v11+5F0]");
				obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v871 @ r8_v11+5E8] (should have been resolved before IL gen)");
				Text text9 = skipText;
				string text10 = LanguageManager.GetText("tutorial_skip");
				bool flag10 = (object)skipText == null;
				obj = null;
				num = unchecked((nint)"tutorial_skip");
				if (flag10)
				{
					break;
				}
				nint num2 = (nint)text9;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v904 @ r8_v13 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj2 = 0;
				skipText.text = text10;
				bool flag11 = titleKey == null;
				Text text11 = titleText;
				if (!flag11)
				{
					string text12 = Localized(titleKey);
					obj = (UnityEngine.Object)(object)text12;
					obj2 = 0;
					num = (nint)this;
				}
				else
				{
					obj = (UnityEngine.Object)(object)"";
					num = (nint)skipText;
				}
				if ((object)titleText == null)
				{
					break;
				}
				nint num3 = (nint)text11;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v925 @ r8_v16 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj2 = 0;
				titleText.text = (string)(object)obj;
				bool flag12 = bodyKey == null;
				Text text13 = bodyText;
				if (!flag12)
				{
					string text14 = Localized(bodyKey);
					obj = (UnityEngine.Object)(object)text14;
					obj2 = 0;
					num = (nint)this;
				}
				else
				{
					obj = (UnityEngine.Object)(object)"";
					num = (nint)titleText;
				}
				if ((object)bodyText == null)
				{
					break;
				}
				nint num4 = (nint)text13;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v946 @ r8_v19 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj2 = 0;
				bodyText.text = (string)(object)obj;
				Text text15 = hintText;
				string text17;
				if (interactiveHint)
				{
					string text16 = LanguageManager.GetText("tutorial_hint_try");
					text17 = "▶ " + text16;
					obj2 = 0;
					num = unchecked((nint)"▶ ");
				}
				else
				{
					text17 = LanguageManager.GetText("tutorial_hint_click");
					num = unchecked((nint)"tutorial_hint_click");
				}
				bool flag13 = (object)hintText == null;
				obj = (UnityEngine.Object)(object)text17;
				if (flag13)
				{
					break;
				}
				nint num5 = (nint)text15;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1009 @ r8_v22 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj2 = 0;
				hintText.text = text17;
				bool flag14 = !interactiveHint;
				num = (nint)hintText;
				if (!flag14)
				{
					Color color = accentColor;
				}
				else
				{
					Color color2 = color3;
					Color color = color3;
				}
				bool flag15 = num == 0;
				obj = (UnityEngine.Object)(object)text17;
				if (flag15)
				{
					break;
				}
				object obj20 = num;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1052 @ r8_v24+2A8] (should have been resolved before IL gen)");
				return;
			}
		}
		throw new NullReferenceException();
	}

	private unsafe string Localized(string key)
	{
		//IL_004f: Expected VT, but got Ref
		string text = LanguageManager.GetText(key);
		if (text != null)
		{
			string text2 = text.Replace("\\n", "\n");
			object obj = default;
			string text3 = ColorUtility.ToHtmlStringRGB((Color)(&obj));
			string newValue = "<color=#" + text3 + ">";
			if (text2 != null)
			{
				string text4 = text2.Replace("[", newValue);
				if (text4 != null)
				{
					return text4.Replace("]", "</color>");
				}
			}
		}
		return (string)(object)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CCardInRoutine_003Ed__120))]
	private IEnumerator CardInRoutine()
	{
		_003CCardInRoutine_003Ed__120 obj = new _003CCardInRoutine_003Ed__120(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private Vector2 CardPosition(Rect target, Vector2 size)
	{
		//IL_0536: Expected VT, but got Obj
		//IL_02e2: Expected Obj, but got I4
		//IL_02eb: Expected Obj, but got I4
		//IL_031f: Expected Obj, but got F4
		//IL_034f: Expected F4, but got I
		//IL_035f: Expected F4, but got I
		//IL_038d: Invalid comparison between F4 and I
		//IL_0544: Expected Obj, but got F4
		//IL_0453: Expected Obj, but got VT
		//IL_045b: Invalid comparison between Obj and F4
		//IL_0489: Invalid comparison between F4 and VT
		//IL_04d1: Expected Obj, but got I4
		//IL_04f7: Unknown result type (might be due to invalid IL or missing references)
		//IL_04fc: Expected Obj, but got Unknown
		Rect rect = root.rect;
		Vector2 vector = default;
		float num = (float)vector * 0.5f;
		float num2 = (float)vector * 0.5f;
		if (0f < target.width)
		{
			Vector2[] array = new Vector2[4];
			float num3 = target.height * 0.5f;
			float num4 = num3 + target.yMin;
			float num5 = (float)size * 0.5f;
			float num6 = target.width + target.xMin;
			float num7 = num6 + 26f;
			float num8 = num7 + num5;
			if (array.Length > 0)
			{
				float num9 = target.height * 0.5f;
				float num10 = num9 + target.yMin;
				float num11 = target.xMin - 26f;
				float num12 = (float)size * 0.5f;
				float num13 = num11 - num12;
				if (array.Length > 1)
				{
					float num14 = target.width * 0.5f;
					float num15 = num14 + target.xMin;
					float num16 = target.yMin - 26f;
					object obj = default;
					float num17 = (float)obj * 0.5f;
					float num18 = num16 - num17;
					if (array.Length > 2)
					{
						float num19 = target.width * 0.5f;
						float num20 = num19 + target.xMin;
						float num21 = target.height + target.yMin;
						float num22 = (float)obj * 0.5f;
						float num23 = num21 + 26f;
						float num24 = num23 + num22;
						if (array.Length > 3)
						{
							float num25 = (float)size * 0.5f;
							float num26 = (float)obj * 0.5f;
							object obj2 = 0;
							object obj3 = 0;
							while (true)
							{
								if ((nint)obj3 < array.Length)
								{
									if ((nint)obj2 >= array.Length)
									{
										break;
									}
									object obj4 = num2 ^ -0f;
									float num27 = (float)obj4 + 28f;
									float num28 = num2 - 28f;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v91 @ rax_v12 (UnityEngine.Vector2[])+20+v206 @ rdx_v7*8]");
									float num29 = 0f;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v91 @ rax_v12 (UnityEngine.Vector2[])+24+v206 @ rdx_v7*8]");
									float num30 = 0f;
									float num31 = num27 + num25;
									float num32 = num28 - num25;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v91 @ rax_v12 (UnityEngine.Vector2[])+20+v206 @ rdx_v7*8]");
									if (!(num31 > 0f))
									{
										if (num29 > num32)
										{
											num29 = num32;
										}
									}
									else
									{
										num29 = num31;
									}
									object obj5 = num ^ -0f;
									float num33 = num - 28f;
									float num34 = (float)obj5 + 28f;
									float num35 = num33 - num26;
									float num36 = num34 + num26;
									if (!(num36 > num30))
									{
										if (num30 > num35)
										{
											num30 = num35;
										}
									}
									else
									{
										num30 = num36;
									}
									float num37 = num29 - num25;
									float num38 = num30 - num26;
									float num39 = target.xMin + (float)vector;
									if (num39 > num37)
									{
										float num40 = num37 + (float)size;
										if (num40 > target.xMin)
										{
											object obj6 = vector + vector;
											if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num38))
											{
												float num41 = num38 + (float)obj;
												bool flag = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num41) < System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref vector);
												float num42 = num41 - (float)vector;
												bool flag2 = num42 == 0f;
												bool flag3 = !flag;
												bool flag4 = !flag2;
												object obj7 = flag4 & flag3;
												if (obj7 != null)
												{
													obj2++;
													obj3 = obj2;
													continue;
												}
											}
										}
									}
									return vector;
								}
								return vector;
							}
						}
					}
				}
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (Vector2)ex;
		}
		return vector;
	}

	private unsafe void SetHole(List<RectTransform> targets)
	{
		//IL_0053: Expected F4, but got I4
		//IL_00c5: Expected VT, but got F4
		//IL_00cf: Expected VT, but got Ref
		float num = ((targets == null || targets._size <= 0) ? 0f : ScreenBounds(targets).xMin);
		object obj = default;
		bool flag = (nint)obj <= 0;
		float num2 = num;
		if (!flag)
		{
			float num3 = num - holePadding;
			num2 = num3;
		}
		hole = (Rect)num2;
		ApplyHole((Rect)(&num2));
	}

	private unsafe void ApplyHole(Rect h)
	{
		//IL_0308: Expected I, but got Obj
		//IL_00cd: Expected Obj, but got F4
		//IL_00ba: Expected I, but got Obj
		//IL_0394: Expected native int or pointer, but got VT
		//IL_03a1: Expected native int or pointer, but got VT
		//IL_03b4: Expected F4, but got VT
		//IL_03af: Expected native int or pointer, but got VT
		//IL_03c9: Expected F4, but got I
		//IL_03c4: Expected native int or pointer, but got VT
		//IL_0189: Expected Obj, but got F4
		if (!(root != null))
		{
			return;
		}
		nint num = (nint)typeof(Vector2);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v191 @ rcx_v6 (Il2CppClass<UnityEngine.Vector2>)+B8]");
		nint num2 = 0;
		float num3 = (float)Vector2.one * 5000f;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v192 @ rax_v6 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
		float num4 = 0f * 5000f;
		bool flag;
		if (!(0.5f < h.width))
		{
			flag = true;
		}
		else
		{
			bool flag2 = 0.5f < h.height;
			flag = !flag2;
		}
		if (flag)
		{
			float num5 = h.width * 0.5f;
			float num6 = h.height * 0.5f;
			float xMin = num5 + h.xMin;
			float yMin = num6 + h.yMin;
			nint num7 = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v349 @ rcx_v26 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num8 = 0;
			((Rect*)(nint)h)->m_XMin = xMin;
			((Rect*)(nint)h)->m_YMin = yMin;
			((Rect*)(nint)h)->m_Width = (float)Vector2.zero;
			Rect rect = h;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v347 @ rax_v31 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
			((Rect*)(nint)rect)->m_Height = 0f;
		}
		Vector2 vector = default;
		RectTransform[] array2 = default;
		float yMax = default;
		RectTransform[] array3 = default;
		float num14 = default;
		float num15 = default;
		RectTransform[] array4 = default;
		while (true)
		{
			RectTransform[] array = dims;
			object obj = num3 ^ -0f;
			float num9 = h.height + h.yMin;
			array[0].anchoredPosition = vector;
			float num10 = num3 - (float)obj;
			if (!(0f < num10))
			{
				float num11 = num4 - num9;
				if (0f < num11)
				{
					goto IL_03f9;
				}
				array[0].sizeDelta = vector;
				array2 = dims;
			}
			float yMin2 = num4 ^ -0f;
			float xMin2 = num3 ^ -0f;
			SetRect(array2[1], xMin2, yMin2, num3, yMax);
			array3 = dims;
			object obj2 = num3 ^ -0f;
			float num12 = h.height + h.yMin;
			array3[2].anchoredPosition = vector;
			float num13 = num12 - h.yMin;
			num14 = h.xMin - (float)obj2;
			if (0f < num13)
			{
				goto IL_0202;
			}
			goto IL_03f9;
			IL_0415:
			if (!(0f < num15))
			{
				array4[3].sizeDelta = vector;
				break;
			}
			continue;
			IL_0202:
			float num16 = h.width + h.xMin;
			float num17 = h.height + h.yMin;
			array4[3].anchoredPosition = vector;
			float num18 = num3 - num16;
			num15 = num17 - h.yMin;
			if (0f < num18)
			{
				break;
			}
			goto IL_0415;
			IL_03f9:
			if (!(0f < num14))
			{
				array3[2].sizeDelta = vector;
				array4 = dims;
				goto IL_0202;
			}
			goto IL_0415;
		}
		GameObject gameObject = frame.gameObject;
		bool active = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
		gameObject.SetActive(active);
		if (!flag)
		{
			frame.anchoredPosition = vector;
			frame.sizeDelta = vector;
		}
	}

	private static void SetRect(RectTransform rect, float xMin, float yMin, float xMax, float yMax)
	{
		Vector2 vector = default;
		rect.anchoredPosition = vector;
		float num = xMax - xMin;
		object obj = default;
		float num2 = (float)obj - yMin;
		if (0f < num)
		{
		}
		if (0f < num2)
		{
		}
		rect.sizeDelta = vector;
	}

	private unsafe Rect ScreenBounds(List<RectTransform> targets)
	{
		//IL_02b4: Expected native int or pointer, but got VT
		//IL_0111: Expected Obj, but got I4
		//IL_012e: Expected Obj, but got Ref
		//IL_0277: Expected VT, but got Ref
		//IL_0187: Expected I, but got Obj
		//IL_01a3: Invalid comparison between F4 and I
		//IL_021f: Expected VT, but got Ref
		//IL_0243: Expected Obj, but got I4
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		UnityEngine.Object obj = default;
		List<object>.Enumerator enumerator2 = default;
		Behaviour behaviour = default;
		float num3 = default;
		float xMin = default;
		_003C_003Ec__DisplayClass126_0 CS_0024_003C_003E8__locals9 = default;
		float num4 = default;
		Rect rect3 = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				if (!(obj != null))
				{
					continue;
				}
				if ((object)obj == null)
				{
					break;
				}
				GameObject gameObject = ((Component)obj).gameObject;
				if ((object)gameObject != null)
				{
					if (!gameObject.activeInHierarchy)
					{
						continue;
					}
					((Component)obj).GetComponentsInChildren(false, boundsGraphics);
					if (boundsGraphics != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						nint num = 0;
						object obj2 = 0;
						while (enumerator2.MoveNext())
						{
							bool flag = (object)behaviour == null;
							UnityEngine.Object obj3 = (UnityEngine.Object)(&enumerator2);
							if (!flag)
							{
								if (!behaviour.enabled)
								{
									continue;
								}
								if ((object)behaviour != null)
								{
									nint num2 = (nint)behaviour;
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v869 @ r8_v14 (Il2CppClass<UnityEngine.Behaviour>)+298] (should have been resolved before IL gen)");
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v852 @ rax_v41+C]");
									if (!(0.01f > 0f))
									{
										Rect rect = VisibleRect((Graphic)behaviour);
										if (!(1f > num3) && !(1f > num3))
										{
											RectTransform rectTransform = ((Graphic)behaviour).rectTransform;
											Add(rectTransform, (Rect)(&xMin));
											xMin = rect.xMin;
											num = (nint)System.Runtime.CompilerServices.Unsafe.AsPointer(ref CS_0024_003C_003E8__locals9);
											obj2 = 1;
										}
									}
									continue;
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
							unsafe void Add(RectTransform rt, Rect local)
							{
								//IL_017b: Expected VT, but got Ref
								//IL_0192: Expected VT, but got Ref
								//IL_02bc: Unknown result type (might be due to invalid IL or missing references)
								//IL_02c1: Expected Obj, but got Unknown
								//IL_01f2: Expected Obj, but got I
								//IL_030a: Expected Obj, but got I
								Canvas componentInParent = rt.GetComponentInParent<Canvas>();
								Camera cam;
								if (componentInParent != null)
								{
									Canvas rootCanvas = componentInParent.rootCanvas;
									if (rootCanvas.renderMode != RenderMode.ScreenSpaceOverlay)
									{
										Canvas rootCanvas2 = componentInParent.rootCanvas;
										Camera worldCamera = rootCanvas2.worldCamera;
										cam = worldCamera;
										goto IL_0268;
									}
								}
								cam = null;
								goto IL_0268;
								IL_0268:
								Vector2[] array = new Vector2[4];
								_ = local.xMin;
								_ = local.yMin;
								float num5 = local.height + local.yMin;
								_ = local.xMin;
								float num6 = local.width + local.xMin;
								float num7 = local.height + local.yMin;
								float num8 = local.width + local.xMin;
								_ = local.yMin;
								Camera camera = null;
								Camera camera2 = null;
								Vector2 vector2 = default;
								float num9 = default;
								object obj5 = default;
								Vector2 vector3 = default;
								while ((nint)camera < array.Length)
								{
									Vector3 vector = rt.TransformPoint((Vector3)(&vector2));
									Vector2 screenPoint = RectTransformUtility.WorldToScreenPoint(cam, (Vector3)(&num9));
									bool flag2 = RectTransformUtility.ScreenPointToLocalPointInRectangle(root, screenPoint, null, out var localPoint);
									Vector2 max;
									if (CS_0024_003C_003E8__locals9.any)
									{
										Vector2 min = CS_0024_003C_003E8__locals9.min;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ r9 (<>c__DisplayClass126_0&)+10]");
										object obj4 = 0;
										if (localPoint <= CS_0024_003C_003E8__locals9.min)
										{
											min = localPoint;
										}
										if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj5) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4))
										{
											obj4 = obj5;
										}
										CS_0024_003C_003E8__locals9.min = min;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ r9 (<>c__DisplayClass126_0&)+18]");
										object obj6 = 0;
										if (CS_0024_003C_003E8__locals9.max > localPoint && System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj5))
										{
											obj6 = obj5;
										}
										max = vector3;
									}
									else
									{
										CS_0024_003C_003E8__locals9.min = localPoint;
										CS_0024_003C_003E8__locals9.any = true;
										max = vector3;
									}
									camera2 = (Camera)(camera2 + 1);
									CS_0024_003C_003E8__locals9.max = max;
									vector2 = vector3;
									camera = camera2;
								}
							}
						}
						((List<Graphic>.Enumerator*)(&enumerator2))->Dispose();
						if (obj2 == null)
						{
							Rect rect2 = ((RectTransform)obj).rect;
							Add((RectTransform)obj, (Rect)(&num4));
							num = (nint)System.Runtime.CompilerServices.Unsafe.AsPointer(ref CS_0024_003C_003E8__locals9);
						}
						continue;
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<RectTransform>.Enumerator*)(&enumerator))->Dispose();
			((Rect*)(nint)rect3)->m_XMin = 0f;
			return rect3;
		}
		throw new NullReferenceException();
	}

	private unsafe static Rect VisibleRect(Graphic graphic)
	{
		//IL_015d: Expected VT, but got Obj
		//IL_004a: Expected I, but got Obj
		//IL_0052: Expected I, but got Obj
		//IL_0062: Expected Obj, but got I
		//IL_0145: Expected native int or pointer, but got VT
		//IL_009e: Expected Obj, but got I
		//IL_0133: Expected F4, but got Obj
		//IL_012e: Expected native int or pointer, but got VT
		//IL_00f8: Expected I, but got Obj
		//IL_010a: Invalid comparison between F4 and Obj
		//IL_0182: Expected I, but got Obj
		//IL_0194: Invalid comparison between F4 and Obj
		//IL_01d4: Expected native int or pointer, but got VT
		Rect rect2 = default;
		if ((object)graphic != null)
		{
			RectTransform rectTransform = graphic.rectTransform;
			if ((object)rectTransform != null)
			{
				Rect rect = rectTransform.rect;
				nint num = (nint)typeof(Text);
				nint num2 = (nint)graphic;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v156 @ r8_v2 (Il2CppClass<UnityEngine.UI.Text>)+130]");
				object obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v119 @ r9_v1 (Il2CppClass<UnityEngine.UI.Graphic>)+130]");
				nint num3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v156 @ r8_v2 (Il2CppClass<UnityEngine.UI.Text>)+130]");
				if (num3 >= 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v119 @ r9_v1 (Il2CppClass<UnityEngine.UI.Graphic>)+C8]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v172 @ rcx_v8+FFFFFFF8+v158 @ rcx_v5*8]");
					if (0 == (nint)typeof(Text))
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v119 @ r9_v1 (Il2CppClass<UnityEngine.UI.Graphic>)+5D8] (should have been resolved before IL gen)");
						string value = default;
						if (!string.IsNullOrEmpty(value))
						{
							nint num4 = (nint)graphic;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v252 @ rdx_v10 (Il2CppClass<UnityEngine.UI.Graphic>)+628] (should have been resolved before IL gen)");
							float num5 = default;
							object obj3 = default;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num5) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
							{
								nint num6 = (nint)graphic;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v282 @ rdx_v12 (Il2CppClass<UnityEngine.UI.Graphic>)+658] (should have been resolved before IL gen)");
								if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num5) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
								{
									TextAnchor alignment = ((Text)graphic).alignment;
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul r8d\"");
									((Rect*)(nint)rect2)->m_XMin = num5;
								}
								goto IL_01a6;
							}
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1811B2C80");
						object obj4 = default;
						((Rect*)(nint)rect2)->m_XMin = (float)obj4;
						goto IL_01a6;
					}
				}
				((Rect*)(nint)rect2)->m_XMin = rect.xMin;
				goto IL_01a6;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (Rect)ex;
		IL_01a6:
		return rect2;
	}

	private unsafe void LateUpdate()
	{
		//IL_0117: Expected VT, but got Ref
		if (!(root != null))
		{
			return;
		}
		GameObject gameObject = root.gameObject;
		if (gameObject.activeSelf && interactiveHint)
		{
			float unscaledTime = Time.unscaledTime;
			float num = unscaledTime * 4f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
			float num2 = num * 0.5f;
			float num3 = num2 + 0.5f;
			if (0f > num3 || num3 > 1f)
			{
			}
			Color color = default;
			hintText.color = (Color)(&color);
		}
	}

	[IteratorStateMachine(typeof(_003CFollowSceneFade_003Ed__130))]
	private IEnumerator FollowSceneFade()
	{
		_003CFollowSceneFade_003Ed__130 obj = new _003CFollowSceneFade_003Ed__130(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CFadeRoot_003Ed__131))]
	private IEnumerator FadeRoot(float target)
	{
		_003CFadeRoot_003Ed__131 obj = new _003CFadeRoot_003Ed__131(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.target = target;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CCloseRoutine_003Ed__132))]
	private IEnumerator CloseRoutine(Action done)
	{
		_003CCloseRoutine_003Ed__132 obj = new _003CCloseRoutine_003Ed__132(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.done = done;
		return obj;
	}

	private static void Stretch(RectTransform rect)
	{
		Vector2 vector = default;
		rect.anchorMin = vector;
		rect.anchorMax = vector;
		rect.offsetMax = vector;
		rect.offsetMin = vector;
	}

	private unsafe static Image CreateImage(Transform parent, string name, Color color, bool raycast)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_0042: Expected VT, but got Obj
		//IL_0075: Expected I, but got Obj
		//IL_0085: Expected Obj, but got I
		//IL_00ae: Expected VT, but got Obj
		//IL_00ff: Expected VT, but got Obj
		//IL_012d: Expected I, but got Obj
		//IL_013d: Expected Obj, but got I
		//IL_01d6: Expected VT, but got Obj
		//IL_01ef: Expected VT, but got Obj
		//IL_0221: Expected VT, but got Obj
		//IL_0237: Expected VT, but got Obj
		//IL_0281: Expected VT, but got I4
		//IL_0290: Expected Obj, but got I
		//IL_0298: Expected VT, but got Obj
		//IL_02b3: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		bool flag2 = raycast;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v155 @ rdx_v22 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag3 = obj == null;
				flag2 = raycast;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag3)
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v318 @ rdx_v20 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag4 = obj3 == null;
					flag2 = raycast;
					Type type2 = typeFromHandle2;
					if (flag4)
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
					bool flag5 = (object)gameObject == null;
					Color color2 = (Color)array;
					flag2 = false;
					text = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						Transform transform = gameObject.transform;
						bool flag6 = (object)transform == null;
						color2 = (Color)array;
						flag2 = false;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag6)
						{
							transform.SetParent(parent, worldPositionStays: false);
							Image component = gameObject.GetComponent<Image>();
							bool flag7 = (object)component == null;
							color2 = (Color)0;
							flag2 = false;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag7)
							{
								object obj5 = default;
								component.color = (Color)(&obj5);
								component.raycastTarget = raycast;
								return component;
							}
						}
					}
					goto IL_02c5;
				}
			}
			return (Image)(object)new IndexOutOfRangeException();
		}
		goto IL_02c5;
		IL_02c5:
		throw new NullReferenceException();
	}

	private unsafe static Text CreateText(Transform parent, string name, int size, Color color, TextAnchor alignment)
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v159 @ rdx_v31 (Il2CppClass<System.Type[]>)+40]");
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v337 @ rdx_v29 (Il2CppClass<System.Type[]>)+40]");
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
								component.supportRichText = true;
								component.raycastTarget = false;
								component.horizontalOverflow = HorizontalWrapMode.Wrap;
								component.verticalOverflow = VerticalWrapMode.Overflow;
								Font currentFont = LanguageManager.GetCurrentFont();
								bool flag7 = currentFont == null;
								Font font = currentFont;
								if (flag7)
								{
									Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
									font = builtinResource;
								}
								component.font = font;
								return component;
							}
						}
					}
					goto IL_0361;
				}
			}
			return (Text)(object)new IndexOutOfRangeException();
		}
		goto IL_0361;
		IL_0361:
		throw new NullReferenceException();
	}

	public MassageTutorial()
	{
		//IL_007d: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45A80]");
		dimColor = (Color)0;
		_ = 4095483690L;
		startDelay = 0.8f;
		tipDelay = 0.6f;
		_ = 4285253887L;
		Color color = default;
		cardColor = color;
		_ = 4290304756L;
		titleColor = color;
		_ = 4284633841L;
		bodyColor = color;
		_ = 4285253887L;
		accentColor = color;
		holePadding = 14f;
		cardWidth = 540f;
		titleSize = 32;
		frameColor = color;
		bodySize = 24;
		hintSize = 20;
		tipsReady = true;
		Queue<TipDef> queue = new Queue<TipDef>();
		tipQueue = queue;
		queuedTips = (HashSet<string>)(object)new HashSet<object>();
		dims = new RectTransform[4];
		boundsGraphics = new List<Graphic>();
		sceneVisible = 1f;
	}
}
