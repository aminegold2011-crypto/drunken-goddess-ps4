using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

using Object = UnityEngine.Object;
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
			if (!((UnityEngine.Object)(object)MassageGaugeUI.Instance != (UnityEngine.Object)null))
			{
				return new List<RectTransform>();
			}
			MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
			List<RectTransform> list;
			if (MassageGaugeUI.Instance != null)
			{
				list = new List<RectTransform>();
				if (!((UnityEngine.Object)(object)massageGaugeUI.arousalGauge != (UnityEngine.Object)null))
				{
					goto IL_0124;
				}
				if (massageGaugeUI.arousalGauge != null)
				{
					Transform transform = ((Component)massageGaugeUI.arousalGauge).transform;
					if (list != null)
					{
						bool flag = transform == null;
						RectTransform val = null;
						if (!flag)
						{
							bool flag2 = (object)((object)transform).GetType() != typeof(RectTransform);
							val = null;
							if (!flag2)
							{
								val = (RectTransform)(object)transform;
							}
							if (val == null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								goto IL_0188;
							}
						}
						list.Add(val);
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
			if (!((UnityEngine.Object)(object)MassageGaugeUI.Instance != (UnityEngine.Object)null))
			{
				return new List<RectTransform>();
			}
			MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
			List<RectTransform> list;
			if (MassageGaugeUI.Instance != null)
			{
				list = new List<RectTransform>();
				if (!((UnityEngine.Object)(object)massageGaugeUI.affectionLevelText != (UnityEngine.Object)null))
				{
					goto IL_00cb;
				}
				if (massageGaugeUI.affectionLevelText != null)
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
			if (!((UnityEngine.Object)(object)massageGaugeUI.rageText != (UnityEngine.Object)null))
			{
				goto IL_015a;
			}
			if (massageGaugeUI.rageText != null)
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
			bool flag = (UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			if (PartCondition.Instance != null)
			{
				return PartCondition.Instance.IsInPain(p);
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal bool _003CStiffRects_003Eb__114_0(string p)
		{
			bool flag = (UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			if (PartCondition.Instance != null)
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
			if (_003C_003E4__this != null)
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
			if (_003C_003E4__this != null)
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
			bool flag = (UnityEngine.Object)(object)list != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			ActionListPanel actionListPanel = list;
			if (list != null)
			{
				return actionListPanel.currentPart == firstPart;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal bool _003CGuideRoutine_003Eb__2()
		{
			bool flag = (UnityEngine.Object)(object)order != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			if (order != null)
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
			if ((UnityEngine.Object)(object)list != (UnityEngine.Object)null)
			{
				ActionListPanel actionListPanel = list;
				if (list == null)
				{
					goto IL_0133;
				}
				if (actionListPanel.currentPart == secondPart)
				{
					return ListRects();
				}
			}
			MassageTutorial massageTutorial = _003C_003E4__this;
			if (_003C_003E4__this != null)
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
			bool flag = (UnityEngine.Object)(object)order != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			if (order != null)
			{
				return order.IsFull;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal int _003CGuideRoutine_003Eb__5()
		{
			if ((UnityEngine.Object)(object)list != (UnityEngine.Object)null)
			{
				ActionListPanel actionListPanel = list;
				if (list != null)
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
			bool flag = (UnityEngine.Object)(object)order != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			ActionOrderManager actionOrderManager = order;
			if (order != null)
			{
				return actionOrderManager._003CIsConfirming_003Ek__BackingField;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal List<RectTransform> _003CGuideRoutine_003Eb__7()
		{
			if ((UnityEngine.Object)(object)order != (UnityEngine.Object)null)
			{
				if (order == null)
				{
					goto IL_01e5;
				}
				if (order.IsFull)
				{
					RectTransform area;
					if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
					{
						area = null;
					}
					else
					{
						MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
						if (_003CInstance_003Ek__BackingField == null)
						{
							goto IL_01e5;
						}
						area = massageTutorial.confirmArea;
					}
					Func<List<RectTransform>> auto = AutoConfirmRects;
					return Area(area, auto);
				}
			}
			if ((UnityEngine.Object)(object)list != (UnityEngine.Object)null)
			{
				ActionListPanel actionListPanel = list;
				if (list == null)
				{
					goto IL_01e5;
				}
				if (!(actionListPanel.currentPart != firstPart))
				{
					return ListRects();
				}
			}
			MassageTutorial massageTutorial2 = _003C_003E4__this;
			if (_003C_003E4__this != null)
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
			bool flag = (UnityEngine.Object)(object)order != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			ActionOrderManager actionOrderManager = order;
			if (order != null)
			{
				return actionOrderManager._003CIsConfirming_003Ek__BackingField;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal int _003CGuideRoutine_003Eb__9()
		{
			if ((UnityEngine.Object)(object)order != (UnityEngine.Object)null)
			{
				if (order == null)
				{
					goto IL_010f;
				}
				if (order.IsFull)
				{
					return 2;
				}
			}
			if ((UnityEngine.Object)(object)list != (UnityEngine.Object)null)
			{
				ActionListPanel actionListPanel = list;
				if (list != null)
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
		private int _003C_003E1__state;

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

		private bool MoveNext()
		{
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
					if (_003C_003E4__this != null)
					{
						goto IL_011e;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if (_003C_003E4__this != null)
					{
						LayoutRebuilder.ForceRebuildLayoutImmediate(massageTutorial.card);
						if (massageTutorial.card != null)
						{
							Rect rect = massageTutorial.card.rect;
							object obj2 = default;
							Vector2 size = default;
							Vector2 anchoredPosition = _003C_003E4__this.CardPosition(obj2, size);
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
				if (massageTutorial.cardGroup != null)
				{
					massageTutorial.cardGroup.alpha = massageTutorial.sceneVisible;
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				}
			}
			else if (massageTutorial.cardGroup != null)
			{
				massageTutorial.cardGroup.alpha = 1f;
				goto IL_01db;
			}
			goto IL_0210;
		}

		bool IEnumerator.MoveNext()
		{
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
		private int _003C_003E1__state;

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
					if (_003C_003E4__this == null)
					{
						goto IL_02a9;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if (_003C_003E4__this == null)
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
				if (_003C_003E4__this == null)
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
						if (massageTutorial.blocker != null)
						{
							massageTutorial.blocker.SetActive(true);
							massageTutorial.clicked = false;
							WaitForSeconds val = new WaitForSeconds(0.25f);
							_003C_003E2__current = val;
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
		private int _003C_003E1__state;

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
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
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
				if (_003C_003E4__this == null)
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
		private int _003C_003E1__state;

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

		private bool MoveNext()
		{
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
						if (_003C_003E4__this != null)
						{
							List<RectTransform> hole = default;
							_003C_003E4__this.SetHole(hole);
							if (massageTutorial.card != null)
							{
								Rect rect = massageTutorial.card.rect;
								object obj3 = default;
								Vector2 size = default;
								Vector2 anchoredPosition = _003C_003E4__this.CardPosition(obj3, size);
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
						if (_003C_003E4__this != null)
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
				if (_003C_003E4__this != null)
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
						if (massageTutorial.blocker != null)
						{
							massageTutorial.blocker.SetActive(false);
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
					if (_003C_003E4__this == null)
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
		private int _003C_003E1__state;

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
			MassageTutorial massageTutorial = _003C_003E4__this;
			float num;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
				{
					if (!((UnityEngine.Object)(object)massageTutorial.root != (UnityEngine.Object)null))
					{
						goto IL_03a7;
					}
					if (massageTutorial.root != null)
					{
						GameObject gameObject = ((Component)massageTutorial.root).gameObject;
						if (gameObject != null)
						{
							gameObject.SetActive(true);
							if (massageTutorial.rootGroup != null)
							{
								bool flag = target < 0f;
								bool flag2 = target == 0f;
								bool flag3 = !flag;
								bool flag4 = !flag2;
								bool blocksRaycasts = flag4 & flag3;
								massageTutorial.rootGroup.blocksRaycasts = blocksRaycasts;
								if (massageTutorial.rootGroup != null)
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
				if (_003C_003E4__this != null)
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
				if (massageTutorial.rootGroup != null)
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
			else if (massageTutorial.rootGroup != null)
			{
				massageTutorial.rootGroup.alpha = target;
				if (0f < target)
				{
					goto IL_03a7;
				}
				if (massageTutorial.root != null)
				{
					GameObject gameObject2 = ((Component)massageTutorial.root).gameObject;
					if (gameObject2 != null)
					{
						gameObject2.SetActive(false);
						goto IL_03a7;
					}
				}
			}
			goto IL_03ad;
		}

		bool IEnumerator.MoveNext()
		{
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
		private int _003C_003E1__state;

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
				if (!((UnityEngine.Object)(object)FadeInOut.Instance != (UnityEngine.Object)null))
				{
					goto IL_016c;
				}
				if (FadeInOut.Instance != null)
				{
					float blackAlpha = FadeInOut.Instance.BlackAlpha;
					if (!(blackAlpha > 0.001f))
					{
						goto IL_016c;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDD20");
					FadeInOut fadeInOut = default;
					if (fadeInOut != null)
					{
						float blackAlpha2 = fadeInOut.BlackAlpha;
						if (_003C_003E4__this != null)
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
				if (_003C_003E4__this != null && massageTutorial.root != null)
				{
					GameObject gameObject = ((Component)massageTutorial.root).gameObject;
					if (gameObject != null)
					{
						gameObject.SetActive(true);
						if (massageTutorial.rootGroup != null)
						{
							massageTutorial.rootGroup.blocksRaycasts = true;
							if (massageTutorial.rootGroup != null)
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
			if (_003C_003E4__this == null)
			{
				goto IL_02c0;
			}
			massageTutorial.sceneVisible = 1f;
			goto IL_02f7;
		}

		bool IEnumerator.MoveNext()
		{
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
		private int _003C_003E1__state;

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
		private int _003C_003E1__state;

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
					bool flag2 = _003C_003E4__this == null;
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
					if (_003C_003E4__this == null)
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
			if (_003C_003E4__this != null)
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
								bool flag7 = massageTutorial.skipButton == null;
								num2 = unchecked((nint)null);
								num = (nint)key;
								if (!flag7)
								{
									massageTutorial.skipButton.SetActive(false);
									bool flag8 = massageTutorial.blocker == null;
									num2 = unchecked((nint)null);
									num = (nint)massageTutorial.skipButton;
									if (!flag8)
									{
										massageTutorial.blocker.SetActive(true);
										WaitForSeconds val = new WaitForSeconds(0.25f);
										_003C_003E2__current = val;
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
			string text3 = string.Format("[MassageTutorial] {0} after guide skipped (skip={1}, seen={2}, targets={3})", array);
			Debug.Log((object)text3);
			return false;
			IL_0643:
			throw new NullReferenceException();
		}

		bool IEnumerator.MoveNext()
		{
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
		private int _003C_003E1__state;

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
		private int _003C_003E1__state;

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
	private static MassageTutorial _003CInstance_003Ek__BackingField;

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

	public static MassageTutorial Instance
	{
		[CompilerGenerated]
		get
		{
			return _003CInstance_003Ek__BackingField;
		}
		[CompilerGenerated]
		private set
		{
			_003CInstance_003Ek__BackingField = value;
		}
	}

	public static bool IsRunning
	{
		get
		{
			bool flag = (UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField != null)
			{
				if (massageTutorial.guideRunning)
				{
					return true;
				}
				MassageTutorial massageTutorial2 = _003CInstance_003Ek__BackingField;
				if (_003CInstance_003Ek__BackingField != null)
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
			bool flag = (UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField != null)
			{
				if (massageTutorial.guidePending)
				{
					MassageTutorial massageTutorial2 = _003CInstance_003Ek__BackingField;
					if (_003CInstance_003Ek__BackingField == null)
					{
						goto IL_008d;
					}
					if (!massageTutorial2.ordersReleased)
					{
						return true;
					}
				}
				MassageTutorial massageTutorial3 = _003CInstance_003Ek__BackingField;
				if (_003CInstance_003Ek__BackingField != null)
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
			bool flag = (UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField != null)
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
			if ((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null)
			{
				MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
				if (_003CInstance_003Ek__BackingField != null)
				{
					if (!massageTutorial.guideRunning)
					{
						goto IL_009c;
					}
					MassageTutorial massageTutorial2 = _003CInstance_003Ek__BackingField;
					if (_003CInstance_003Ek__BackingField != null)
					{
						if (massageTutorial2.guideMassageDone)
						{
							goto IL_009c;
						}
						MassageTutorial massageTutorial3 = _003CInstance_003Ek__BackingField;
						if (_003CInstance_003Ek__BackingField != null)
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
			if (MassageStateManager.Instance != null)
			{
				return massageStateManager._003CState_003Ek__BackingField;
			}
			return (MassageState)(object)new NullReferenceException();
		}
	}

	private void Awake()
	{
		_003CInstance_003Ek__BackingField = this;
		Action value = ApplyTexts;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = ApplyTexts;
		LanguageManager.OnLanguageChanged -= value;
		Action<string> value2 = HandlePartChanged;
		PartCondition.OnChanged -= value2;
		if ((UnityEngine.Object)(object)root != (UnityEngine.Object)null)
		{
			GameObject gameObject = ((Component)root).gameObject;
			Object.Destroy((UnityEngine.Object)(object)gameObject);
		}
		if ((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField == (UnityEngine.Object)(object)this)
		{
			_003CInstance_003Ek__BackingField = null;
		}
	}

	private void Start()
	{
		if (disableInEditor)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1807F5DA0");
			object obj = default;
			if (obj != null)
			{
				((Behaviour)this).enabled = false;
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
			IEnumerator enumerator = GuideRoutine(fromSceneStart: true);
			Coroutine val = ((MonoBehaviour)this).StartCoroutine(enumerator);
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
		IEnumerator enumerator = GuideRoutine(fromSceneStart: false);
		Coroutine val = ((MonoBehaviour)this).StartCoroutine(enumerator);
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
		if (ArinRequest.Instance != null)
		{
			arinRequest.fixedOrder = null;
		}
		ordersReleased = true;
		guidePending = false;
		Action done = () =>
		{
			guideRunning = false;
		};
		IEnumerator enumerator = CloseRoutine(done);
		Coroutine val = ((MonoBehaviour)this).StartCoroutine(enumerator);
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
		if (guidePending)
		{
			return;
		}
		bool flag = (UnityEngine.Object)(object)DataManager.instance == (UnityEngine.Object)null;
		if (flag)
		{
			return;
		}
		if (tipsReady != flag)
		{
			goto IL_00da;
		}
		Object val = (UnityEngine.Object)(object)ActionOrderManager.Instance;
		if ((UnityEngine.Object)(object)ActionOrderManager.Instance != (UnityEngine.Object)null)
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
			Queue<TipDef> val2 = tipQueue;
			if (val2._size > 0 && IsCalm())
			{
				object tip = ((Queue<object>)(object)tipQueue).Dequeue();
				_003CTipRoutine_003Ed__91 obj = new _003CTipRoutine_003Ed__91(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.tip = (TipDef)tip;
				Coroutine val3 = ((MonoBehaviour)this).StartCoroutine((IEnumerator)obj);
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
					bool flag3 = (UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null;
					if (!flag3)
					{
						return flag3;
					}
					if (PartCondition.Instance == null)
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
					bool flag3 = (UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null;
					if (!flag3)
					{
						return flag3;
					}
					if (PartCondition.Instance == null)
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
		if (!guidePending && tipsReady && !Seen("massage_tip_pain") && (UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null)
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
		if (!((UnityEngine.Object)(object)MassageStateManager.Instance != (UnityEngine.Object)null))
		{
			goto IL_03e7;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if (MassageStateManager.Instance != null)
		{
			MassageState massageState = massageStateManager._003CState_003Ek__BackingField;
			if (massageStateManager._003CState_003Ek__BackingField != null)
			{
				float num = massageState.time * 60f;
				if (!(0.5f > num) && massageState.rageCount <= 3)
				{
					Object val = (UnityEngine.Object)(object)ActionOrderManager.Instance;
					bool flag = (UnityEngine.Object)(object)ActionOrderManager.Instance == (UnityEngine.Object)null;
					if (!flag)
					{
						if (ActionOrderManager.Instance == null)
						{
							goto IL_03ed;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v87 @ rbx_v5 (UnityEngine.Object)+20]");
						if ((nint)0 == (flag ? 1 : 0))
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
							Object val2 = default;
							if (!(val2 != (UnityEngine.Object)null))
							{
								goto IL_01e5;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
							object obj = default;
							if (obj == null)
							{
								goto IL_03ed;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v111 @ rax_v47+20]");
							if ((nint)0 == 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
								object obj2 = default;
								if (obj2 == null)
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
		Object val3 = default;
		bool flag2 = val3 != (UnityEngine.Object)null;
		bool flag3 = !flag2;
		Object val4 = null;
		if (!flag3)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
			SleepCutController sleepCutController = default;
			if (sleepCutController == null)
			{
				goto IL_03ed;
			}
			bool isOpen = sleepCutController.IsOpen;
			val4 = null;
			if (isOpen)
			{
				goto IL_03e7;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
		Object val5 = default;
		if (val5 != (UnityEngine.Object)null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
			object obj3 = default;
			if (obj3 == null)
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
		Object val6 = default;
		if (val6 != (UnityEngine.Object)null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502690");
			object obj4 = default;
			if (obj4 == null)
			{
				goto IL_03ed;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v115 @ rax_v40+160]");
			if ((nint)0 != 0)
			{
				goto IL_03e7;
			}
		}
		UIManager uIManager = Object.FindFirstObjectByType<UIManager>();
		if ((UnityEngine.Object)(object)uIManager == (UnityEngine.Object)null)
		{
			return true;
		}
		if (uIManager != null)
		{
			return !uIManager._003CIsChangingPose_003Ek__BackingField;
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
		bool flag = (UnityEngine.Object)(object)DataManager.instance != (UnityEngine.Object)null;
		if (!flag)
		{
			return flag;
		}
		DataManager instance = DataManager.instance;
		if (DataManager.instance != null)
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
		if ((UnityEngine.Object)(object)area != (UnityEngine.Object)null)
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
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
		if (!((UnityEngine.Object)(object)MassageGaugeUI.Instance != (UnityEngine.Object)null))
		{
			return new List<RectTransform>();
		}
		if (MassageGaugeUI.Instance != null)
		{
			return MassageGaugeUI.Instance.GetGaugeRects();
		}
		return (List<RectTransform>)(object)new NullReferenceException();
	}

	private static List<RectTransform> ArousalRects()
	{
		RectTransform area;
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
				if (!((UnityEngine.Object)(object)MassageGaugeUI.Instance != (UnityEngine.Object)null))
				{
					return new List<RectTransform>();
				}
				MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
				List<RectTransform> list;
				if (MassageGaugeUI.Instance != null)
				{
					list = new List<RectTransform>();
					if (!((UnityEngine.Object)(object)massageGaugeUI.arousalGauge != (UnityEngine.Object)null))
					{
						goto IL_0124;
					}
					if (massageGaugeUI.arousalGauge != null)
					{
						Transform transform = ((Component)massageGaugeUI.arousalGauge).transform;
						if (list != null)
						{
							bool flag = transform == null;
							RectTransform val = null;
							if (!flag)
							{
								bool flag2 = (object)((object)transform).GetType() != typeof(RectTransform);
								val = null;
								if (!flag2)
								{
									val = (RectTransform)(object)transform;
								}
								if (val == null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
									goto IL_0188;
								}
							}
							list.Add(val);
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
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
				if (!((UnityEngine.Object)(object)MassageGaugeUI.Instance != (UnityEngine.Object)null))
				{
					return new List<RectTransform>();
				}
				MassageGaugeUI massageGaugeUI = MassageGaugeUI.Instance;
				List<RectTransform> list;
				if (MassageGaugeUI.Instance != null)
				{
					list = new List<RectTransform>();
					if (!((UnityEngine.Object)(object)massageGaugeUI.affectionLevelText != (UnityEngine.Object)null))
					{
						goto IL_00cb;
					}
					if (massageGaugeUI.affectionLevelText != null)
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
				if (!((UnityEngine.Object)(object)massageGaugeUI.rageText != (UnityEngine.Object)null))
				{
					goto IL_015a;
				}
				if (massageGaugeUI.rageText != null)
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
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
		UIManager uIManager = Object.FindFirstObjectByType<UIManager>();
		if ((UnityEngine.Object)(object)uIManager != (UnityEngine.Object)null)
		{
			if (uIManager == null)
			{
				goto IL_013b;
			}
			RectTransform sRect = uIManager.SRect;
			if ((UnityEngine.Object)(object)sRect != (UnityEngine.Object)null)
			{
				RectTransform sRect2 = uIManager.SRect;
				if (list == null)
				{
					goto IL_013b;
				}
				list.Add(sRect2);
			}
			RectTransform mRect = uIManager.MRect;
			if ((UnityEngine.Object)(object)mRect != (UnityEngine.Object)null)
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
		TargetManager[] array = Object.FindObjectsByType<TargetManager>((FindObjectsSortMode)0);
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
				if (((Behaviour)array[(object)text2]).isActiveAndEnabled && targetManager.partKey != except)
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
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
		if ((UnityEngine.Object)(object)ActionListPanel.Instance != (UnityEngine.Object)null)
		{
			if (ActionListPanel.Instance != null)
			{
				if (!ActionListPanel.Instance.IsOpen)
				{
					goto IL_009b;
				}
				if (ActionListPanel.Instance != null)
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
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
		if (!((UnityEngine.Object)(object)ActionOrderManager.Instance != (UnityEngine.Object)null))
		{
			return new List<RectTransform>();
		}
		if (ActionOrderManager.Instance != null)
		{
			return ActionOrderManager.Instance.GetSlotRects();
		}
		return (List<RectTransform>)(object)new NullReferenceException();
	}

	private static List<RectTransform> ConfirmRects()
	{
		RectTransform area;
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
		if ((UnityEngine.Object)(object)ActionOrderManager.Instance != (UnityEngine.Object)null)
		{
			if (ActionOrderManager.Instance != null)
			{
				RectTransform confirmRect = ActionOrderManager.Instance.ConfirmRect;
				if (!((UnityEngine.Object)(object)confirmRect != (UnityEngine.Object)null))
				{
					goto IL_00ae;
				}
				if (ActionOrderManager.Instance != null)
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
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
		OptionButtons optionButtons = Object.FindFirstObjectByType<OptionButtons>();
		if ((UnityEngine.Object)(object)optionButtons != (UnityEngine.Object)null)
		{
			if (optionButtons != null)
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
		if (!((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null))
		{
			area = null;
		}
		else
		{
			MassageTutorial massageTutorial = _003CInstance_003Ek__BackingField;
			if (_003CInstance_003Ek__BackingField == null)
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
		List<RectTransform> list = new List<RectTransform>();
		UIManager uIManager = Object.FindFirstObjectByType<UIManager>();
		object obj;
		Object val;
		if ((UnityEngine.Object)(object)uIManager != (UnityEngine.Object)null)
		{
			bool flag = uIManager == null;
			obj = 0;
			val = (UnityEngine.Object)(object)uIManager;
			if (flag)
			{
				goto IL_0206;
			}
			RectTransform nextRect = uIManager.NextRect;
			if ((UnityEngine.Object)(object)nextRect != (UnityEngine.Object)null)
			{
				RectTransform nextRect2 = uIManager.NextRect;
				bool flag2 = list == null;
				obj = 0;
				val = (UnityEngine.Object)(object)uIManager;
				if (flag2)
				{
					goto IL_0206;
				}
				list.Add(nextRect2);
			}
		}
		TimeGaugeUI timeGaugeUI = Object.FindFirstObjectByType<TimeGaugeUI>();
		if (!((UnityEngine.Object)(object)timeGaugeUI != (UnityEngine.Object)null))
		{
			goto IL_0201;
		}
		bool flag3 = timeGaugeUI == null;
		obj = 0;
		val = (UnityEngine.Object)(object)timeGaugeUI;
		NullReferenceException ex;
		if (!flag3)
		{
			Transform transform = ((Component)timeGaugeUI).transform;
			bool flag4 = list == null;
			obj = 0;
			val = (UnityEngine.Object)(object)timeGaugeUI;
			if (!flag4)
			{
				bool flag5 = transform == null;
				RectTransform val2 = null;
				if (!flag5)
				{
					bool flag6 = (object)((object)transform).GetType() != typeof(RectTransform);
					val2 = null;
					if (!flag6)
					{
						val2 = (RectTransform)(object)transform;
					}
					bool flag7 = val2 == null;
					obj = 0;
					ex = (NullReferenceException)(object)transform;
					val = (UnityEngine.Object)(object)typeof(RectTransform);
					if (flag7)
					{
						goto IL_0260;
					}
				}
				list.Add(val2);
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
		nint num = (nint)typeof(_003C_003Ec);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v44 @ rcx_v3 (Il2CppClass<MassageTutorial+_003C_003Ec>)+B8]");
		nint num2 = 0;
		bool flag = _003C_003Ec._003C_003E9__113_0 != null;
		List<RectTransform> result = (List<RectTransform>)num2;
		if (!flag)
		{
			Func<string, bool> func = (string p) =>
			{
				bool flag2 = (UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null;
				if (!flag2)
				{
					return flag2;
				}
				if (PartCondition.Instance == null)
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
				bool flag = (UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null;
				if (!flag)
				{
					return flag;
				}
				if (PartCondition.Instance == null)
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
		List<RectTransform> list = new List<RectTransform>();
		TargetManager[] array = Object.FindObjectsByType<TargetManager>((FindObjectsSortMode)0);
		bool flag = array == null;
		Behaviour val = null;
		Behaviour val2 = null;
		Behaviour item = null;
		if (flag)
		{
			goto IL_0289;
		}
		object obj = default;
		NullReferenceException ex;
		while (true)
		{
			if ((nint)val2 < array.Length)
			{
				if ((nint)val >= array.Length)
				{
					break;
				}
				TargetManager targetManager = array[(object)val];
				bool flag2 = array[(object)val] == null;
				item = val2;
				if (!flag2)
				{
					if (!((Behaviour)array[(object)val]).isActiveAndEnabled)
					{
						goto IL_0269;
					}
					bool flag3 = match == null;
					item = (Behaviour)(object)array[(object)val];
					if (!flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [match @ rcx (System.Func`2<System.String, System.Boolean>)+18] (should have been resolved before IL gen)");
						if (obj == null)
						{
							goto IL_0269;
						}
						Transform transform = ((Component)array[(object)val]).transform;
						bool flag4 = list == null;
						item = (Behaviour)(object)array[(object)val];
						if (!flag4)
						{
							bool flag5 = transform == null;
							RectTransform val3 = null;
							if (!flag5)
							{
								bool flag6 = (object)((object)transform).GetType() != typeof(RectTransform);
								val3 = null;
								if (!flag6)
								{
									val3 = (RectTransform)(object)transform;
								}
								bool flag7 = val3 == null;
								ex = (NullReferenceException)(object)transform;
								item = (Behaviour)(object)typeof(RectTransform);
								if (flag7)
								{
									goto IL_02e9;
								}
							}
							list.Add(val3);
							RectTransform labelRect = array[(object)val].LabelRect;
							if ((UnityEngine.Object)(object)labelRect != (UnityEngine.Object)null)
							{
								RectTransform labelRect2 = array[(object)val].LabelRect;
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
			val = (Behaviour)(object)(val + 1);
			val2 = val;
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
		if (!((UnityEngine.Object)(object)root == (UnityEngine.Object)null))
		{
			return;
		}
		Object val3;
		Object val;
		Object val2;
		Type[] array;
		if ((UnityEngine.Object)(object)ActionOrderManager.Instance != (UnityEngine.Object)null)
		{
			bool flag = ActionOrderManager.Instance == null;
			val = null;
			array = null;
			val2 = (UnityEngine.Object)(object)ActionOrderManager.Instance;
			if (flag)
			{
				goto IL_1b81;
			}
			Canvas componentInParent = ((Component)ActionOrderManager.Instance).GetComponentInParent<Canvas>(true);
			val3 = (UnityEngine.Object)(object)componentInParent;
		}
		else
		{
			val3 = null;
		}
		if (val3 != (UnityEngine.Object)null)
		{
			bool flag2 = val3 == null;
			val = null;
			array = null;
			val2 = val3;
			if (flag2)
			{
				goto IL_1b81;
			}
			Canvas rootCanvas = ((Canvas)val3).rootCanvas;
			val3 = (UnityEngine.Object)(object)rootCanvas;
		}
		Type[] array2 = new Type[5];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag3 = array2 == null;
		val = null;
		array = null;
		val2 = (UnityEngine.Object)(object)typeof(RectTransform);
		GameObject val4;
		CanvasScaler component2;
		Vector2 val6 = default;
		float matchWidthOrHeight;
		float num6;
		bool flag10;
		if (!flag3)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1242 @ rdx_v173 (Il2CppClass<System.Type[]>)+40]");
				val = (UnityEngine.Object)(object)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag4 = obj == null;
				array = null;
				val2 = (UnityEngine.Object)(object)typeFromHandle;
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
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag5 = obj3 == null;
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
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag6 = obj5 == null;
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
				object obj6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj7 = default;
				bool flag7 = obj7 == null;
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
				object obj8 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj9 = default;
				bool flag8 = obj9 == null;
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
			val4 = new GameObject("MassageTutorial", array2);
			bool flag9 = val4 == null;
			flag10 = false;
			val = (UnityEngine.Object)(object)"MassageTutorial";
			array = array2;
			val2 = (UnityEngine.Object)(object)val4;
			if (!flag9)
			{
				Transform transform = val4.transform;
				bool flag11 = transform == null;
				flag10 = false;
				val = null;
				array = array2;
				val2 = (UnityEngine.Object)(object)val4;
				if (!flag11)
				{
					transform.SetParent((Transform)null, false);
					Canvas component = val4.GetComponent<Canvas>();
					bool flag12 = component == null;
					flag10 = false;
					val = (UnityEngine.Object)(object)0;
					array = null;
					val2 = (UnityEngine.Object)(object)val4;
					if (!flag12)
					{
						component.renderMode = (RenderMode)0;
						component.sortingOrder = 1000;
						component2 = val4.GetComponent<CanvasScaler>();
						CanvasScaler val5;
						if (val3 != (UnityEngine.Object)null)
						{
							bool flag13 = val3 == null;
							flag10 = false;
							val = null;
							array = null;
							val2 = val3;
							if (flag13)
							{
								goto IL_1b81;
							}
							CanvasScaler component3 = ((Component)val3).GetComponent<CanvasScaler>();
							val5 = component3;
						}
						else
						{
							val5 = null;
						}
						if (!((UnityEngine.Object)(object)val5 != (UnityEngine.Object)null))
						{
							bool flag14 = component2 == null;
							flag10 = false;
							val = null;
							array = null;
							val2 = (UnityEngine.Object)(object)val5;
							if (!flag14)
							{
								component2.m_UiScaleMode = (ScaleMode)1;
								component2.referenceResolution = val6;
								matchWidthOrHeight = 0.5f;
								num6 = 1080f;
								array = null;
								goto IL_1cab;
							}
						}
						else
						{
							bool flag15 = val5 == null;
							flag10 = false;
							val = null;
							array = null;
							val2 = (UnityEngine.Object)(object)val5;
							if (!flag15)
							{
								bool flag16 = component2 == null;
								flag10 = false;
								val = null;
								array = null;
								val2 = (UnityEngine.Object)(object)val5;
								if (!flag16)
								{
									component2.m_UiScaleMode = val5.m_UiScaleMode;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v452 @ rbx_v24 (UnityEngine.UI.CanvasScaler)+30]");
									num6 = 0f;
									component2.referenceResolution = val6;
									component2.m_ScreenMatchMode = val5.m_ScreenMatchMode;
									matchWidthOrHeight = val5.m_MatchWidthOrHeight;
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
		object obj10 = default;
		Color val7 = (Color)(obj10 - 80);
		_ = 0;
		Image val8 = CreateImage((Transform)(object)root, "Blocker", val7, raycast: true);
		bool flag17 = val8 == null;
		matchWidthOrHeight = 0f;
		num6 = 0f;
		flag10 = true;
		val = (UnityEngine.Object)(object)"Blocker";
		array = (Type[])val7;
		val2 = (UnityEngine.Object)(object)root;
		if (!flag17)
		{
			RectTransform rectTransform = ((Graphic)val8).rectTransform;
			nint num7 = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v630 @ rcx_v86 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num8 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v519 @ rdx_v70 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
			num6 = 0f;
			bool flag18 = rectTransform == null;
			matchWidthOrHeight = 0f;
			flag10 = true;
			val = (UnityEngine.Object)(object)num8;
			array = (Type[])val7;
			val2 = (UnityEngine.Object)(object)typeof(Vector2);
			if (!flag18)
			{
				rectTransform.anchorMin = val6;
				rectTransform.anchorMax = val6;
				nint num9 = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2306 @ rax_v100 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				nint num10 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2307 @ rcx_v91 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				num6 = 0f;
				rectTransform.offsetMax = val6;
				rectTransform.offsetMin = val6;
				GameObject gameObject = ((Component)val8).gameObject;
				bool flag19 = gameObject == null;
				matchWidthOrHeight = (float)val6;
				flag10 = true;
				val = null;
				array = null;
				val2 = (UnityEngine.Object)(object)val8;
				if (!flag19)
				{
					Button val9 = gameObject.AddComponent<Button>();
					bool flag20 = val9 == null;
					matchWidthOrHeight = (float)val6;
					flag10 = true;
					val = (UnityEngine.Object)(object)0;
					array = null;
					val2 = (UnityEngine.Object)(object)gameObject;
					if (!flag20)
					{
						UnityAction val10 = () =>
						{
							clicked = true;
						};
						bool flag21 = val9.m_OnClick == null;
						matchWidthOrHeight = (float)val6;
						flag10 = false;
						val = (UnityEngine.Object)(object)this;
						array = (Type[])0;
						val2 = (UnityEngine.Object)(object)val10;
						if (!flag21)
						{
							((UnityEvent)val9.m_OnClick).AddListener(val10);
							GameObject gameObject2 = ((Component)val8).gameObject;
							blocker = gameObject2;
							matchWidthOrHeight = (float)frameColor;
							Color color = (Color)(obj10 - 80);
							_ = frameColor;
							Image val11 = (frameImage = CreateImage((Transform)(object)root, "Frame", color, raycast: false));
							RoundedSprite.Apply(frameImage, 18f, ringOnly: true);
							bool flag22 = frameImage == null;
							num6 = 18f;
							flag10 = false;
							val = (UnityEngine.Object)(object)val11;
							array = (Type[])1;
							val2 = (UnityEngine.Object)(object)frameImage;
							if (!flag22)
							{
								RectTransform val12 = (frame = ((Graphic)frameImage).rectTransform);
								bool flag23 = frame == null;
								num6 = 18f;
								flag10 = false;
								val = (UnityEngine.Object)(object)val12;
								array = (Type[])1;
								val2 = (UnityEngine.Object)(object)frame;
								if (!flag23)
								{
									frame.pivot = val6;
									frame.anchorMax = val6;
									frame.anchorMin = val6;
									matchWidthOrHeight = (float)cardColor;
									Color color2 = (Color)(obj10 - 80);
									_ = cardColor;
									Image val13 = CreateImage((Transform)(object)root, "Card", color2, raycast: true);
									RoundedSprite.Apply(val13, 22f);
									bool flag24 = val13 == null;
									num6 = 22f;
									flag10 = false;
									val = (UnityEngine.Object)(object)"Card";
									array = null;
									val2 = (UnityEngine.Object)(object)val13;
									if (!flag24)
									{
										RectTransform val14 = (card = ((Graphic)val13).rectTransform);
										bool flag25 = card == null;
										num6 = 22f;
										flag10 = false;
										val = (UnityEngine.Object)(object)val14;
										array = null;
										val2 = (UnityEngine.Object)(object)card;
										if (!flag25)
										{
											card.pivot = val6;
											card.anchorMax = val6;
											card.anchorMin = val6;
											GameObject gameObject3 = ((Component)val13).gameObject;
											bool flag26 = gameObject3 == null;
											num6 = 22f;
											flag10 = false;
											val = null;
											array = null;
											val2 = (UnityEngine.Object)(object)val13;
											if (!flag26)
											{
												CanvasGroup val15 = gameObject3.AddComponent<CanvasGroup>();
												cardGroup = val15;
												GameObject gameObject4 = ((Component)val13).gameObject;
												bool flag27 = gameObject4 == null;
												num6 = 22f;
												flag10 = false;
												val = null;
												array = null;
												val2 = (UnityEngine.Object)(object)val13;
												if (!flag27)
												{
													Button val16 = gameObject4.AddComponent<Button>();
													bool flag28 = val16 == null;
													num6 = 22f;
													flag10 = false;
													val = (UnityEngine.Object)(object)0;
													array = null;
													val2 = (UnityEngine.Object)(object)gameObject4;
													if (!flag28)
													{
														UnityAction val17 = () =>
														{
															clicked = true;
														};
														bool flag29 = val16.m_OnClick == null;
														num6 = 22f;
														flag10 = false;
														val = (UnityEngine.Object)(object)this;
														array = (Type[])0;
														val2 = (UnityEngine.Object)(object)val17;
														if (!flag29)
														{
															((UnityEvent)val16.m_OnClick).AddListener(val17);
															GameObject gameObject5 = ((Component)val13).gameObject;
															bool flag30 = gameObject5 == null;
															num6 = 22f;
															flag10 = false;
															val = null;
															array = null;
															val2 = (UnityEngine.Object)(object)val13;
															if (!flag30)
															{
																VerticalLayoutGroup val18 = gameObject5.AddComponent<VerticalLayoutGroup>();
																int num11 = default;
																RectOffset val19 = new RectOffset(32, 32, 26, num11);
																bool flag31 = val18 == null;
																num6 = 22f;
																flag10 = true;
																val = (UnityEngine.Object)(object)32;
																array = (Type[])32;
																val2 = (UnityEngine.Object)(object)val19;
																if (!flag31)
																{
																	((LayoutGroup)val18).padding = val19;
																	((HorizontalOrVerticalLayoutGroup)val18).spacing = 12f;
																	((HorizontalOrVerticalLayoutGroup)val18).childControlHeight = true;
																	((HorizontalOrVerticalLayoutGroup)val18).childControlWidth = true;
																	((HorizontalOrVerticalLayoutGroup)val18).childForceExpandWidth = true;
																	((HorizontalOrVerticalLayoutGroup)val18).childForceExpandHeight = false;
																	GameObject gameObject6 = ((Component)val13).gameObject;
																	bool flag32 = gameObject6 == null;
																	num6 = 12f;
																	flag10 = true;
																	val = null;
																	array = null;
																	val2 = (UnityEngine.Object)(object)val13;
																	if (!flag32)
																	{
																		ContentSizeFitter val20 = gameObject6.AddComponent<ContentSizeFitter>();
																		bool flag33 = val20 == null;
																		num6 = 12f;
																		flag10 = true;
																		val = (UnityEngine.Object)(object)0;
																		array = null;
																		val2 = (UnityEngine.Object)(object)gameObject6;
																		if (!flag33)
																		{
																			val20.verticalFit = (FitMode)2;
																			bool flag34 = card == null;
																			num6 = 12f;
																			flag10 = true;
																			val = (UnityEngine.Object)(object)2;
																			array = null;
																			val2 = (UnityEngine.Object)(object)card;
																			if (!flag34)
																			{
																				card.sizeDelta = val6;
																				Type[] array3 = new Type[2];
																				Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																				bool flag35 = array3 == null;
																				matchWidthOrHeight = (float)val6;
																				num6 = 12f;
																				flag10 = true;
																				val = null;
																				array = null;
																				val2 = (UnityEngine.Object)(object)typeof(RectTransform);
																				if (!flag35)
																				{
																					if ((object)typeFromHandle6 != null)
																					{
																						nint num12 = (nint)array3;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2420 @ rdx_v156 (Il2CppClass<System.Type[]>)+40]");
																						object obj11 = 0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																						object obj12 = default;
																						bool flag36 = obj12 == null;
																						matchWidthOrHeight = (float)val6;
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
																						object obj13 = 0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																						object obj14 = default;
																						bool flag37 = obj14 == null;
																						matchWidthOrHeight = (float)val6;
																						num6 = 12f;
																						flag10 = true;
																						array = null;
																						Type type12 = typeFromHandle7;
																						if (flag37)
																						{
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																							Transform val21 = default;
																							throw val21;
																						}
																					}
																					array3[1] = typeFromHandle7;
																					GameObject val22 = new GameObject("Top", array3);
																					bool flag38 = val22 == null;
																					matchWidthOrHeight = (float)val6;
																					num6 = 12f;
																					flag10 = false;
																					val = (UnityEngine.Object)(object)"Top";
																					array = array3;
																					val2 = (UnityEngine.Object)(object)val22;
																					if (!flag38)
																					{
																						Transform transform2 = val22.transform;
																						bool flag39 = transform2 == null;
																						matchWidthOrHeight = (float)val6;
																						num6 = 12f;
																						flag10 = false;
																						val = null;
																						array = array3;
																						val2 = (UnityEngine.Object)(object)val22;
																						if (!flag39)
																						{
																							transform2.SetParent((Transform)(object)card, false);
																							HorizontalLayoutGroup component4 = val22.GetComponent<HorizontalLayoutGroup>();
																							bool flag40 = component4 == null;
																							matchWidthOrHeight = (float)val6;
																							num6 = 12f;
																							flag10 = false;
																							val = (UnityEngine.Object)(object)0;
																							array = null;
																							val2 = (UnityEngine.Object)(object)val22;
																							if (!flag40)
																							{
																								((HorizontalOrVerticalLayoutGroup)component4).childControlHeight = true;
																								((HorizontalOrVerticalLayoutGroup)component4).childControlWidth = true;
																								((HorizontalOrVerticalLayoutGroup)component4).childForceExpandWidth = true;
																								((HorizontalOrVerticalLayoutGroup)component4).childForceExpandHeight = false;
																								Transform transform3 = val22.transform;
																								Color color3 = (Color)(obj10 - 80);
																								_ = accentColor;
																								Text val23 = CreateText(transform3, "Step", hintSize, color3, (TextAnchor)num11);
																								stepText = val23;
																								Transform transform4 = val22.transform;
																								matchWidthOrHeight = (float)bodyColor;
																								Color val24 = (Color)(obj10 - 80);
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C4]");
																								num6 = 0f;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C8]");
																								object obj15 = 0;
																								_ = bodyColor;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C4]");
																								_ = 0;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C8]");
																								_ = 0;
																								_ = 1057803469;
																								Text val25 = (skipText = CreateText(transform4, "Skip", hintSize, val24, (TextAnchor)num11));
																								val2 = (UnityEngine.Object)(object)skipText;
																								bool flag41 = skipText == null;
																								flag10 = (byte)(int)val24 != 0;
																								val = (UnityEngine.Object)(object)val25;
																								array = (Type[])hintSize;
																								if (!flag41)
																								{
																									nint num14 = (nint)val2;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2499 @ r8_v68 (Il2CppClass<UnityEngine.Object>)+2D0]");
																									array = (Type[])0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v2499 @ r8_v68 (Il2CppClass<UnityEngine.Object>)+2C8] (should have been resolved before IL gen)");
																									bool flag42 = skipText == null;
																									flag10 = (byte)(int)val24 != 0;
																									val = (UnityEngine.Object)(object)1;
																									val2 = (UnityEngine.Object)(object)skipText;
																									if (!flag42)
																									{
																										GameObject gameObject7 = ((Component)skipText).gameObject;
																										bool flag43 = gameObject7 == null;
																										flag10 = (byte)(int)val24 != 0;
																										val = null;
																										val2 = (UnityEngine.Object)(object)skipText;
																										if (!flag43)
																										{
																											Button val26 = gameObject7.AddComponent<Button>();
																											bool flag44 = val26 == null;
																											flag10 = (byte)(int)val24 != 0;
																											val = (UnityEngine.Object)(object)0;
																											val2 = (UnityEngine.Object)(object)gameObject7;
																											if (!flag44)
																											{
																												UnityAction val27 = () =>
																												{
																													skipRequested = true;
																												};
																												bool flag45 = val26.m_OnClick == null;
																												flag10 = false;
																												val = (UnityEngine.Object)(object)this;
																												array = (Type[])0;
																												val2 = (UnityEngine.Object)(object)val27;
																												if (!flag45)
																												{
																													((UnityEvent)val26.m_OnClick).AddListener(val27);
																													bool flag46 = skipText == null;
																													flag10 = false;
																													val = (UnityEngine.Object)(object)val27;
																													array = null;
																													val2 = (UnityEngine.Object)(object)skipText;
																													if (!flag46)
																													{
																														GameObject gameObject8 = ((Component)skipText).gameObject;
																														skipButton = gameObject8;
																														matchWidthOrHeight = (float)titleColor;
																														Color val28 = (Color)(obj10 - 80);
																														_ = titleColor;
																														Text val29 = (titleText = CreateText((Transform)(object)card, "Title", titleSize, val28, (TextAnchor)num11));
																														bool flag47 = titleText == null;
																														flag10 = (byte)(int)val28 != 0;
																														val = (UnityEngine.Object)(object)val29;
																														array = (Type[])titleSize;
																														val2 = (UnityEngine.Object)(object)titleText;
																														if (!flag47)
																														{
																															titleText.fontStyle = (FontStyle)1;
																															matchWidthOrHeight = (float)titleColor;
																															Color val30 = (Color)(obj10 - 80);
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+B4]");
																															num6 = 0f;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+B8]");
																															obj15 = 0;
																															_ = titleColor;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+B4]");
																															_ = 0;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+B8]");
																															_ = 0;
																															_ = 1048576000;
																															Image val31 = CreateImage((Transform)(object)card, "Line", val30, raycast: false);
																															bool flag48 = val31 == null;
																															flag10 = false;
																															val = (UnityEngine.Object)(object)"Line";
																															array = (Type[])val30;
																															val2 = (UnityEngine.Object)(object)card;
																															if (!flag48)
																															{
																																GameObject gameObject9 = ((Component)val31).gameObject;
																																bool flag49 = gameObject9 == null;
																																flag10 = false;
																																val = null;
																																array = (Type[])val30;
																																val2 = (UnityEngine.Object)(object)val31;
																																if (!flag49)
																																{
																																	LayoutElement val32 = gameObject9.AddComponent<LayoutElement>();
																																	bool flag50 = val32 == null;
																																	flag10 = false;
																																	val = (UnityEngine.Object)(object)0;
																																	array = (Type[])val30;
																																	val2 = (UnityEngine.Object)(object)gameObject9;
																																	if (!flag50)
																																	{
																																		val32.preferredHeight = 2f;
																																		matchWidthOrHeight = (float)bodyColor;
																																		Color val33 = (Color)(obj10 - 80);
																																		_ = bodyColor;
																																		Text val34 = (bodyText = CreateText((Transform)(object)card, "Body", bodySize, val33, (TextAnchor)num11));
																																		bool flag51 = bodyText == null;
																																		num6 = 2f;
																																		flag10 = (byte)(int)val33 != 0;
																																		val = (UnityEngine.Object)(object)val34;
																																		array = (Type[])bodySize;
																																		val2 = (UnityEngine.Object)(object)bodyText;
																																		if (!flag51)
																																		{
																																			bodyText.lineSpacing = 1.15f;
																																			Color color4 = (Color)(obj10 - 80);
																																			_ = bodyColor;
																																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C4]");
																																			_ = 0;
																																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MassageTutorial)+C8]");
																																			_ = 0;
																																			_ = 1058642330;
																																			Text val35 = CreateText((Transform)(object)card, "Hint", hintSize, color4, (TextAnchor)num11);
																																			hintText = val35;
																																			Rect h = (Rect)(obj10 - 80);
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
		Transform transform5 = val4.transform;
		Transform val38;
		NullReferenceException ex;
		Transform typeFromHandle8;
		if (transform5 == null)
		{
			root = null;
		}
		else
		{
			bool flag52 = (object)((object)transform5).GetType() != typeof(RectTransform);
			Transform val36 = null;
			if (!flag52)
			{
				val36 = transform5;
			}
			bool flag53 = val36 == null;
			flag10 = false;
			typeFromHandle8 = (Transform)(object)typeof(RectTransform);
			if (flag53)
			{
				goto IL_1f09;
			}
			root = (RectTransform)(object)val36;
			bool flag54 = (object)((object)transform5).GetType() != typeof(RectTransform);
			Transform val37 = null;
			if (!flag54)
			{
				val37 = transform5;
			}
			bool flag55 = val37 == null;
			flag10 = false;
			ex = (NullReferenceException)(object)transform5;
			val38 = (Transform)(object)typeof(RectTransform);
			if (flag55)
			{
				goto IL_1f19;
			}
		}
		CanvasGroup val39 = (rootGroup = val4.GetComponent<CanvasGroup>());
		bool flag56 = rootGroup == null;
		flag10 = false;
		val = (UnityEngine.Object)(object)val39;
		val2 = (UnityEngine.Object)(object)rootGroup;
		if (flag56)
		{
			goto IL_1b81;
		}
		rootGroup.alpha = 0f;
		bool flag57 = false;
		CanvasScaler val40 = null;
		object obj16 = 0;
		object arg = default;
		while (true)
		{
			object obj17 = obj10 + 32;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string name = $"Dim{arg}";
			matchWidthOrHeight = (float)dimColor;
			Color val41 = (Color)(obj10 - 80);
			_ = dimColor;
			Image val42 = CreateImage((Transform)(object)root, name, val41, raycast: true);
			RectTransform[] array4 = dims;
			bool flag58 = val42 == null;
			num6 = 0f;
			flag10 = true;
			array = (Type[])val41;
			val38 = (Transform)(object)root;
			if (flag58)
			{
				break;
			}
			RectTransform rectTransform2 = ((Graphic)val42).rectTransform;
			bool flag59 = dims == null;
			num6 = 0f;
			flag10 = true;
			array = (Type[])val41;
			val38 = (Transform)(object)val42;
			if (flag59)
			{
				break;
			}
			bool flag60 = (nint)val40 >= array4.Length;
			num6 = 0f;
			flag10 = true;
			array = (Type[])val41;
			val38 = (Transform)(object)val40;
			if (!flag60)
			{
				array4[(object)val40] = rectTransform2;
				val38 = (Transform)(object)dims;
				bool flag61 = dims == null;
				num6 = 0f;
				flag10 = true;
				array = (Type[])val41;
				if (flag61)
				{
					break;
				}
				CanvasScaler val43 = val40;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+18]");
				bool flag62 = (nint)val43 >= 0;
				num6 = 0f;
				flag10 = true;
				array = (Type[])val41;
				if (!flag62)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					bool flag63 = (nint)0 == 0;
					num6 = 0f;
					flag10 = true;
					array = (Type[])val41;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					val38 = (Transform)(object)0;
					if (flag63)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					((RectTransform)0).pivot = val6;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					((RectTransform)0).anchorMax = val6;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1963 @ rcx_v9 (UnityEngine.Transform)+20+v1787 @ rsi_v17 (UnityEngine.UI.CanvasScaler)*8]");
					((RectTransform)0).anchorMin = val6;
					val40 = (CanvasScaler)(object)(val40 + 1);
					bool flag64 = (nint)val40 < 4;
					flag57 = true;
					obj16 = 0;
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
		typeFromHandle8 = val38;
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
		((MonoBehaviour)this).StopCoroutine("CardInRoutine");
		Coroutine val = ((MonoBehaviour)this).StartCoroutine("CardInRoutine");
	}

	private void ApplyTexts()
	{
		if (!((UnityEngine.Object)(object)root != (UnityEngine.Object)null))
		{
			return;
		}
		Font currentFont = LanguageManager.GetCurrentFont();
		Text[] array = new Text[5];
		bool flag = array == null;
		Object val = (UnityEngine.Object)(object)5;
		object obj = 0;
		nint num = (nint)typeof(Text[]);
		if (!flag)
		{
			if (stepText != null)
			{
				object obj2 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v384 @ rdx_v55+40]");
				val = (UnityEngine.Object)(object)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag2 = obj3 == null;
				obj = 0;
				num = (nint)stepText;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text val2 = default;
					throw val2;
				}
			}
			array[0] = stepText;
			if (titleText != null)
			{
				object obj4 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v571 @ rdx_v53+40]");
				object obj5 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj6 = default;
				bool flag3 = obj6 == null;
				obj = 0;
				Text val3 = titleText;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text val4 = default;
					throw val4;
				}
			}
			array[1] = titleText;
			if (bodyText != null)
			{
				object obj7 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v643 @ rdx_v51+40]");
				object obj8 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj9 = default;
				bool flag4 = obj9 == null;
				obj = 0;
				Text val5 = bodyText;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text val6 = default;
					throw val6;
				}
			}
			array[2] = bodyText;
			if (hintText != null)
			{
				object obj10 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v715 @ rdx_v49+40]");
				object obj11 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj12 = default;
				bool flag5 = obj12 == null;
				obj = 0;
				Text val7 = hintText;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text val8 = default;
					throw val8;
				}
			}
			array[3] = hintText;
			if (skipText != null)
			{
				object obj13 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v787 @ rdx_v47+40]");
				object obj14 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj15 = default;
				bool flag6 = obj15 == null;
				obj = 0;
				Text val9 = skipText;
				if (flag6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj16 = default;
					throw obj16;
				}
			}
			array[4] = skipText;
			object obj17 = 0;
			val = (UnityEngine.Object)(object)skipText;
			obj = 0;
			Color val16 = default;
			while (true)
			{
				if ((nint)obj17 < array.Length)
				{
					bool flag7 = (UnityEngine.Object)(object)currentFont != (UnityEngine.Object)null;
					bool flag8 = !flag7;
					val = null;
					obj = 0;
					if (!flag8)
					{
						bool flag9 = (int)array[obj17] == 0;
						val = null;
						obj = 0;
						num = (nint)currentFont;
						if (flag9)
						{
							break;
						}
						array[obj17].font = currentFont;
						val = (UnityEngine.Object)(object)currentFont;
						obj = 0;
					}
					obj17++;
					continue;
				}
				num = (nint)stepText;
				if (stepText == null)
				{
					break;
				}
				object obj18 = num;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v871 @ r8_v11+5F0]");
				obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v871 @ r8_v11+5E8] (should have been resolved before IL gen)");
				Text val10 = skipText;
				string text = LanguageManager.GetText("tutorial_skip");
				bool flag10 = skipText == null;
				val = null;
				num = unchecked((nint)"tutorial_skip");
				if (flag10)
				{
					break;
				}
				nint num2 = (nint)val10;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v904 @ r8_v13 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj = 0;
				skipText.text = text;
				bool flag11 = titleKey == null;
				Text val11 = titleText;
				if (!flag11)
				{
					string text2 = Localized(titleKey);
					val = (UnityEngine.Object)(object)text2;
					obj = 0;
					num = (nint)this;
				}
				else
				{
					val = (UnityEngine.Object)(object)"";
					num = (nint)skipText;
				}
				if (titleText == null)
				{
					break;
				}
				nint num3 = (nint)val11;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v925 @ r8_v16 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj = 0;
				titleText.text = (string)(object)val;
				bool flag12 = bodyKey == null;
				Text val12 = bodyText;
				if (!flag12)
				{
					string text3 = Localized(bodyKey);
					val = (UnityEngine.Object)(object)text3;
					obj = 0;
					num = (nint)this;
				}
				else
				{
					val = (UnityEngine.Object)(object)"";
					num = (nint)titleText;
				}
				if (bodyText == null)
				{
					break;
				}
				nint num4 = (nint)val12;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v946 @ r8_v19 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj = 0;
				bodyText.text = (string)(object)val;
				Text val13 = hintText;
				string text5;
				if (interactiveHint)
				{
					string text4 = LanguageManager.GetText("tutorial_hint_try");
					text5 = "? " + text4;
					obj = 0;
					num = unchecked((nint)"? ");
				}
				else
				{
					text5 = LanguageManager.GetText("tutorial_hint_click");
					num = unchecked((nint)"tutorial_hint_click");
				}
				bool flag13 = hintText == null;
				val = (UnityEngine.Object)(object)text5;
				if (flag13)
				{
					break;
				}
				nint num5 = (nint)val13;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1009 @ r8_v22 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
				obj = 0;
				hintText.text = text5;
				bool flag14 = !interactiveHint;
				num = (nint)hintText;
				if (!flag14)
				{
					Color val14 = accentColor;
				}
				else
				{
					Color val15 = val16;
					Color val14 = val16;
				}
				bool flag15 = num == 0;
				val = (UnityEngine.Object)(object)text5;
				if (flag15)
				{
					break;
				}
				object obj19 = num;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1052 @ r8_v24+2A8] (should have been resolved before IL gen)");
				return;
			}
		}
		throw new NullReferenceException();
	}

	private string Localized(string key)
	{
		string text = LanguageManager.GetText(key);
		if (text != null)
		{
			string text2 = text.Replace("\\n", "\n");
			object obj = default;
			string text3 = ColorUtility.ToHtmlStringRGB(obj);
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
		Rect rect = root.rect;
		Vector2 val = default;
		float num = (float)val * 0.5f;
		float num2 = (float)val * 0.5f;
		if (0f < target.m_Width)
		{
			Vector2[] array = new Vector2[4];
			float num3 = target.m_Height * 0.5f;
			float num4 = num3 + target.m_YMin;
			float num5 = (float)size * 0.5f;
			float num6 = target.m_Width + target.m_XMin;
			float num7 = num6 + 26f;
			float num8 = num7 + num5;
			if (array.Length > 0)
			{
				float num9 = target.m_Height * 0.5f;
				float num10 = num9 + target.m_YMin;
				float num11 = target.m_XMin - 26f;
				float num12 = (float)size * 0.5f;
				float num13 = num11 - num12;
				if (array.Length > 1)
				{
					float num14 = target.m_Width * 0.5f;
					float num15 = num14 + target.m_XMin;
					float num16 = target.m_YMin - 26f;
					object obj = default;
					float num17 = (float)obj * 0.5f;
					float num18 = num16 - num17;
					if (array.Length > 2)
					{
						float num19 = target.m_Width * 0.5f;
						float num20 = num19 + target.m_XMin;
						float num21 = target.m_Height + target.m_YMin;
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
									float num39 = target.m_XMin + (float)val;
									if (num39 > num37)
									{
										float num40 = num37 + (float)size;
										if (num40 > target.m_XMin)
										{
											object obj6 = val + val;
											if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num38))
											{
												float num41 = num38 + (float)obj;
												bool flag = num41 < (float)val;
												float num42 = num41 - (float)val;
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
									return val;
								}
								return val;
							}
						}
					}
				}
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (Vector2)ex;
		}
		return val;
	}

	private void SetHole(List<RectTransform> targets)
	{
		float num;
		if (targets != null && targets._size > 0)
		{
			Rect val = ScreenBounds(targets);
			num = val.m_XMin;
		}
		else
		{
			num = 0f;
		}
		object obj = default;
		bool flag = (nint)obj <= 0;
		float num2 = num;
		if (!flag)
		{
			float num3 = num - holePadding;
			num2 = num3;
		}
		hole = (Rect)num2;
		ApplyHole(num2);
	}

	private void ApplyHole(Rect h)
	{
		if (!((UnityEngine.Object)(object)root != (UnityEngine.Object)null))
		{
			return;
		}
		nint num = (nint)typeof(Vector2);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v191 @ rcx_v6 (Il2CppClass<UnityEngine.Vector2>)+B8]");
		nint num2 = 0;
		float num3 = (float)Vector2.oneVector * 5000f;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v192 @ rax_v6 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
		float num4 = 0f * 5000f;
		bool flag;
		if (!(0.5f < h.m_Width))
		{
			flag = true;
		}
		else
		{
			bool flag2 = 0.5f < h.m_Height;
			flag = !flag2;
		}
		if (flag)
		{
			float num5 = h.m_Width * 0.5f;
			float num6 = h.m_Height * 0.5f;
			float xMin = num5 + h.m_XMin;
			float yMin = num6 + h.m_YMin;
			nint num7 = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v349 @ rcx_v26 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num8 = 0;
			h.m_XMin = xMin;
			h.m_YMin = yMin;
			h.m_Width = (float)Vector2.zeroVector;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v347 @ rax_v31 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
			h.m_Height = 0f;
		}
		Vector2 val = default;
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
			float num9 = h.m_Height + h.m_YMin;
			array[0].anchoredPosition = val;
			float num10 = num3 - (float)obj;
			if (!(0f < num10))
			{
				float num11 = num4 - num9;
				if (0f < num11)
				{
					goto IL_03f9;
				}
				array[0].sizeDelta = val;
				array2 = dims;
			}
			float yMin2 = num4 ^ -0f;
			float xMin2 = num3 ^ -0f;
			SetRect(array2[1], xMin2, yMin2, num3, yMax);
			array3 = dims;
			object obj2 = num3 ^ -0f;
			float num12 = h.m_Height + h.m_YMin;
			array3[2].anchoredPosition = val;
			float num13 = num12 - h.m_YMin;
			num14 = h.m_XMin - (float)obj2;
			if (0f < num13)
			{
				goto IL_0202;
			}
			goto IL_03f9;
			IL_0415:
			if (!(0f < num15))
			{
				array4[3].sizeDelta = val;
				break;
			}
			continue;
			IL_0202:
			float num16 = h.m_Width + h.m_XMin;
			float num17 = h.m_Height + h.m_YMin;
			array4[3].anchoredPosition = val;
			float num18 = num3 - num16;
			num15 = num17 - h.m_YMin;
			if (0f < num18)
			{
				break;
			}
			goto IL_0415;
			IL_03f9:
			if (!(0f < num14))
			{
				array3[2].sizeDelta = val;
				array4 = dims;
				goto IL_0202;
			}
			goto IL_0415;
		}
		GameObject gameObject = ((Component)frame).gameObject;
		bool active = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
		gameObject.SetActive(active);
		if (!flag)
		{
			frame.anchoredPosition = val;
			frame.sizeDelta = val;
		}
	}

	private static void SetRect(RectTransform rect, float xMin, float yMin, float xMax, float yMax)
	{
		Vector2 val = default;
		rect.anchoredPosition = val;
		float num = xMax - xMin;
		object obj = default;
		float num2 = (float)obj - yMin;
		if (0f < num)
		{
		}
		if (0f < num2)
		{
		}
		rect.sizeDelta = val;
	}

	private unsafe Rect ScreenBounds(List<RectTransform> targets)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		Object val = default;
		List<object>.Enumerator enumerator2 = default;
		Behaviour val2 = default;
		float num3 = default;
		float xMin = default;
		_003C_003Ec__DisplayClass126_0 CS__003C_003E8__locals9 = default;
		float num4 = default;
		Rect val5 = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				if (!(val != (UnityEngine.Object)null))
				{
					continue;
				}
				if (val == null)
				{
					break;
				}
				GameObject gameObject = ((Component)val).gameObject;
				if (gameObject != null)
				{
					if (!gameObject.activeInHierarchy)
					{
						continue;
					}
					((Component)val).GetComponentsInChildren<Graphic>(false, boundsGraphics);
					if (boundsGraphics != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						nint num = 0;
						object obj = 0;
						while (enumerator2.MoveNext())
						{
							bool flag = val2 == null;
							Object val3 = (UnityEngine.Object)(object)(&enumerator2);
							if (!flag)
							{
								if (!val2.enabled)
								{
									continue;
								}
								if (val2 != null)
								{
									nint num2 = (nint)val2;
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v869 @ r8_v14 (Il2CppClass<UnityEngine.Behaviour>)+298] (should have been resolved before IL gen)");
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v852 @ rax_v41+C]");
									if (!(0.01f > 0f))
									{
										Rect val4 = VisibleRect((Graphic)(object)val2);
										if (!(1f > num3) && !(1f > num3))
										{
											RectTransform rectTransform = ((Graphic)val2).rectTransform;
											Add(rectTransform, xMin);
											xMin = val4.m_XMin;
											num = (nint)System.Runtime.CompilerServices.Unsafe.AsPointer(ref CS__003C_003E8__locals9);
											obj = 1;
										}
									}
									continue;
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
							void Add(RectTransform rt, Rect local)
							{
								Canvas componentInParent = ((Component)rt).GetComponentInParent<Canvas>();
								Camera val6;
								if ((UnityEngine.Object)(object)componentInParent != (UnityEngine.Object)null)
								{
									Canvas rootCanvas = componentInParent.rootCanvas;
									RenderMode renderMode = rootCanvas.renderMode;
									if ((int)renderMode != 0)
									{
										Canvas rootCanvas2 = componentInParent.rootCanvas;
										Camera worldCamera = rootCanvas2.worldCamera;
										val6 = worldCamera;
										goto IL_0268;
									}
								}
								val6 = null;
								goto IL_0268;
								IL_0268:
								Vector2[] array = new Vector2[4];
								_ = local.m_XMin;
								_ = local.m_YMin;
								float num5 = local.m_Height + local.m_YMin;
								_ = local.m_XMin;
								float num6 = local.m_Width + local.m_XMin;
								float num7 = local.m_Height + local.m_YMin;
								float num8 = local.m_Width + local.m_XMin;
								_ = local.m_YMin;
								Camera val7 = null;
								Camera val8 = null;
								Vector2 val10 = default;
								float num9 = default;
								Vector2 val12 = default;
								object obj3 = default;
								Vector2 val13 = default;
								while ((nint)val7 < array.Length)
								{
									Vector3 val9 = ((Transform)rt).TransformPoint(val10);
									Vector2 val11 = RectTransformUtility.WorldToScreenPoint(val6, num9);
									bool flag2 = RectTransformUtility.ScreenPointToLocalPointInRectangle(root, val11, (Camera)null, ref val12);
									Vector2 max;
									if (CS__003C_003E8__locals9.any)
									{
										Vector2 min = CS__003C_003E8__locals9.min;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ r9 (_003C_003Ec__DisplayClass126_0&)+10]");
										object obj2 = 0;
										if (val12 <= CS__003C_003E8__locals9.min)
										{
											min = val12;
										}
										if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2))
										{
											obj2 = obj3;
										}
										CS__003C_003E8__locals9.min = min;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ r9 (_003C_003Ec__DisplayClass126_0&)+18]");
										object obj4 = 0;
										if (CS__003C_003E8__locals9.max > val12 && System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
										{
											obj4 = obj3;
										}
										max = val13;
									}
									else
									{
										CS__003C_003E8__locals9.min = val12;
										CS__003C_003E8__locals9.any = true;
										max = val13;
									}
									val8 = (Camera)(object)(val8 + 1);
									CS__003C_003E8__locals9.max = max;
									val10 = val13;
									val7 = val8;
								}
							}
						}
						((List<Graphic>.Enumerator*)(&enumerator2))->Dispose();
						if (obj == null)
						{
							Rect rect = ((RectTransform)val).rect;
							Add((RectTransform)(object)val, num4);
							num = (nint)System.Runtime.CompilerServices.Unsafe.AsPointer(ref CS__003C_003E8__locals9);
						}
						continue;
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<RectTransform>.Enumerator*)(&enumerator))->Dispose();
			val5.m_XMin = 0f;
			return val5;
		}
		throw new NullReferenceException();
	}

	private static Rect VisibleRect(Graphic graphic)
	{
		Rect val = default;
		if (graphic != null)
		{
			RectTransform rectTransform = graphic.rectTransform;
			if (rectTransform != null)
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
									val.m_XMin = num5;
								}
								goto IL_01a6;
							}
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1811B2C80");
						object obj4 = default;
						val.m_XMin = (float)obj4;
						goto IL_01a6;
					}
				}
				val.m_XMin = rect.m_XMin;
				goto IL_01a6;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (Rect)ex;
		IL_01a6:
		return val;
	}

	private void LateUpdate()
	{
		if (!((UnityEngine.Object)(object)root != (UnityEngine.Object)null))
		{
			return;
		}
		GameObject gameObject = ((Component)root).gameObject;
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
			Color val = default;
			((Graphic)hintText).color = val;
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
		Vector2 val = default;
		rect.anchorMin = val;
		rect.anchorMax = val;
		rect.offsetMax = val;
		rect.offsetMin = val;
	}

	private static Image CreateImage(Transform parent, string name, Color color, bool raycast)
	{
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
					GameObject val = new GameObject(name, array);
					bool flag5 = val == null;
					Color val2 = (Color)array;
					flag2 = false;
					text = name;
					runtimeTypeHandle = (RuntimeTypeHandle)val;
					if (!flag5)
					{
						Transform transform = val.transform;
						bool flag6 = transform == null;
						val2 = (Color)array;
						flag2 = false;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)val;
						if (!flag6)
						{
							transform.SetParent(parent, false);
							Image component = val.GetComponent<Image>();
							bool flag7 = component == null;
							val2 = (Color)0;
							flag2 = false;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)val;
							if (!flag7)
							{
								object obj5 = default;
								((Graphic)component).color = obj5;
								((Graphic)component).raycastTarget = raycast;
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

	private static Text CreateText(Transform parent, string name, int size, Color color, TextAnchor alignment)
	{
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
					GameObject val = new GameObject(name, array);
					bool flag4 = val == null;
					num = (int)array;
					Color val2 = (Color)0;
					text = name;
					runtimeTypeHandle = (RuntimeTypeHandle)val;
					if (!flag4)
					{
						Transform transform = val.transform;
						bool flag5 = transform == null;
						num = (int)array;
						val2 = (Color)0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)val;
						if (!flag5)
						{
							transform.SetParent(parent, false);
							Text component = val.GetComponent<Text>();
							bool flag6 = component == null;
							num = 0;
							val2 = (Color)0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)val;
							if (!flag6)
							{
								component.fontSize = size;
								object obj5 = default;
								((Graphic)component).color = obj5;
								TextAnchor alignment2 = default;
								component.alignment = alignment2;
								component.supportRichText = true;
								((Graphic)component).raycastTarget = false;
								component.horizontalOverflow = (HorizontalWrapMode)0;
								component.verticalOverflow = (VerticalWrapMode)1;
								Font currentFont = LanguageManager.GetCurrentFont();
								bool flag7 = (UnityEngine.Object)(object)currentFont == (UnityEngine.Object)null;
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
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45A80]");
		dimColor = (Color)0;
		_ = 4095483690L;
		startDelay = 0.8f;
		tipDelay = 0.6f;
		_ = 4285253887L;
		Color val = default;
		cardColor = val;
		_ = 4290304756L;
		titleColor = val;
		_ = 4284633841L;
		bodyColor = val;
		_ = 4285253887L;
		accentColor = val;
		holePadding = 14f;
		cardWidth = 540f;
		titleSize = 32;
		frameColor = val;
		bodySize = 24;
		hintSize = 20;
		tipsReady = true;
		Queue<TipDef> val2 = new Queue<TipDef>();
		tipQueue = val2;
		HashSet<string> hashSet = (HashSet<string>)(object)new HashSet<object>();
		queuedTips = hashSet;
		RectTransform[] array = new RectTransform[4];
		dims = array;
		List<Graphic> list = new List<Graphic>();
		boundsGraphics = list;
		sceneVisible = 1f;
		((MonoBehaviour)this)..ctor();
	}
}
