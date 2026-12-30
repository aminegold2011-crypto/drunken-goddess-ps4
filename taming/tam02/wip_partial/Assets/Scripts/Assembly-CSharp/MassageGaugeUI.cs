using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class MassageGaugeUI : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CAnimateSleepFill_003Ed__59 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageGaugeUI _003C_003E4__this;

		public float target;

		public float duration;

		private float _003Cstart_003E5__2;

		private float _003Ctimer_003E5__3;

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
		public _003CAnimateSleepFill_003Ed__59(int _003C_003E1__state)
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
			//IL_003b: Expected I4, but got I8
			//IL_00d9: Expected I4, but got I8
			//IL_025c: Expected I4, but got Obj
			//IL_0187: Expected F4, but got I4
			MassageGaugeUI massageGaugeUI = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					Image relaxationSleepFill = massageGaugeUI.relaxationSleepFill;
					if ((object)massageGaugeUI.relaxationSleepFill != null)
					{
						_003Cstart_003E5__2 = relaxationSleepFill.m_FillAmount;
						_003Ctimer_003E5__3 = 0f;
						goto IL_025c;
					}
				}
				goto IL_024e;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_0248;
			}
			_003C_003E1__state = -1;
			goto IL_025c;
			IL_0248:
			return false;
			IL_024e:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_025c:
			if (duration > _003Ctimer_003E5__3)
			{
				float deltaTime = Time.deltaTime;
				float num = (_003Ctimer_003E5__3 = deltaTime + _003Ctimer_003E5__3);
				if ((object)_003C_003E4__this != null)
				{
					float num2 = num / duration;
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
					if ((object)massageGaugeUI.relaxationSleepFill != null)
					{
						float num3 = target - _003Cstart_003E5__2;
						float num4 = num3 * num2;
						float fillAmount = num4 + _003Cstart_003E5__2;
						massageGaugeUI.relaxationSleepFill.fillAmount = fillAmount;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)_003C_003E4__this != null && (object)massageGaugeUI.relaxationSleepFill != null)
			{
				massageGaugeUI.relaxationSleepFill.fillAmount = target;
				goto IL_0248;
			}
			goto IL_024e;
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
	private sealed class _003CFadeText_003Ed__58 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Text text;

		public float targetAlpha;

		public float duration;

		private float _003Cstart_003E5__2;

		private float _003Ctimer_003E5__3;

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
		public _003CFadeText_003Ed__58(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_00b5: Expected I4, but got I8
			//IL_01f8: Expected I4, but got Obj
			//IL_01e5: Expected VT, but got Ref
			//IL_0171: Expected VT, but got Ref
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (!(text != null))
				{
					goto IL_021a;
				}
				if ((object)text == null)
				{
					goto IL_01ea;
				}
				_003Cstart_003E5__2 = text.color.a;
				_003Ctimer_003E5__3 = 0f;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_021a;
				}
				_003C_003E1__state = -1;
			}
			object obj = default;
			if (duration > _003Ctimer_003E5__3)
			{
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ctimer_003E5__3;
				_003Ctimer_003E5__3 = num;
				if ((object)text != null)
				{
					Color color = text.color;
					float num2 = _003Ctimer_003E5__3 / duration;
					if (0f > num2 || num2 > 1f)
					{
					}
					if ((object)text != null)
					{
						text.color = (Color)(&obj);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)text != null)
			{
				Color color2 = text.color;
				if ((object)text != null)
				{
					text.color = (Color)(&obj);
					goto IL_021a;
				}
			}
			goto IL_01ea;
			IL_021a:
			return false;
			IL_01ea:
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
	private sealed class _003CLevelGaugeRoutine_003Ed__52 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public bool isM;

		public MassageGaugeUI _003C_003E4__this;

		public float amount;

		public float from;

		public Action onLevelUp;

		public float duration;

		private GaugeBar _003Cgauge_003E5__2;

		private int _003Ccrossed_003E5__3;

		private float _003Ct_003E5__4;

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
		public _003CLevelGaugeRoutine_003Ed__52(int _003C_003E1__state)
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
			//IL_01cb: Expected I4, but got I8
			//IL_0418: Expected I4, but got Obj
			//IL_0299: Expected F8, but got I4
			//IL_028b: Expected F4, but got I4
			//IL_00c2: Expected F8, but got I4
			//IL_0352: Expected F4, but got I4
			//IL_0150: Expected Obj, but got I4
			//IL_0128: Expected Obj, but got I4
			MassageGaugeUI massageGaugeUI = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					goto IL_040a;
				}
				GaugeBar gaugeBar = (((isM ? 1 : 0) == _003C_003E1__state) ? massageGaugeUI.sGauge : massageGaugeUI.mGauge);
				_003Cgauge_003E5__2 = gaugeBar;
				double num = amount;
				double num4;
				if (amount > 0f)
				{
					float num2 = from + amount;
					float num3 = num2 / 100f;
					num = Math.Floor(num3);
					num4 = num;
				}
				else
				{
					num4 = 0.0;
				}
				bool flag = _003Cgauge_003E5__2 == null;
				if (flag)
				{
					if (num4 > 0.0)
					{
						do
						{
							Action action = onLevelUp;
							if (onLevelUp != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v692.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							}
							num4--;
						}
						while (onLevelUp != null);
					}
					goto IL_018c;
				}
				if (isM == flag)
				{
					massageGaugeUI.sGaugeAnimating = true;
					_003Ccrossed_003E5__3 = 0;
					object obj = 0;
				}
				else
				{
					massageGaugeUI.mGaugeAnimating = true;
					_003Ccrossed_003E5__3 = 0;
					object obj = 0;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_018c;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num5 = deltaTime + _003Ct_003E5__4;
				_003Ct_003E5__4 = num5;
			}
			if (!(duration > 0f))
			{
				goto IL_0245;
			}
			float num6 = _003Ct_003E5__4 / duration;
			if (!(0f > num6))
			{
				if (num6 > 1f)
				{
					goto IL_0245;
				}
			}
			else
			{
				num6 = 0f;
			}
			goto IL_04da;
			IL_0245:
			num6 = 1f;
			goto IL_04da;
			IL_04da:
			double num7 = amount;
			float num8 = num6 * amount;
			float num9 = num8 + from;
			double num11;
			if (amount > 0f)
			{
				float num10 = num9 / 100f;
				num7 = Math.Floor(num10);
				num11 = num7;
			}
			else
			{
				num11 = 0.0;
			}
			if (!((double)_003Ccrossed_003E5__3 < num11))
			{
				goto IL_02e1;
			}
			while (true)
			{
				int num12 = _003Ccrossed_003E5__3 + 1;
				_003Ccrossed_003E5__3 = num12;
				if ((object)_003Cgauge_003E5__2 == null)
				{
					break;
				}
				_003Cgauge_003E5__2.Punch();
				Action action2 = onLevelUp;
				if (onLevelUp != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v666.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
				if ((double)_003Ccrossed_003E5__3 < num11)
				{
					continue;
				}
				goto IL_02e1;
			}
			goto IL_040a;
			IL_02e1:
			if (amount > 0f)
			{
				float num13 = (float)num11 * 100f;
				num9 -= num13;
			}
			else if (0f > num9)
			{
				num9 = 0f;
			}
			if ((object)_003Cgauge_003E5__2 != null)
			{
				_003Cgauge_003E5__2.SetValueImmediate(num9);
				if (num6 < 1f)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if ((object)_003C_003E4__this != null)
				{
					if (!isM)
					{
						massageGaugeUI.sGaugeAnimating = false;
					}
					else
					{
						massageGaugeUI.mGaugeAnimating = false;
					}
					goto IL_018c;
				}
			}
			goto IL_040a;
			IL_040a:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_018c:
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
	private sealed class _003CRelaxationCrossRoutine_003Ed__47 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float from;

		public float to;

		public float duration;

		public MassageGaugeUI _003C_003E4__this;

		private float _003CsecondDuration_003E5__2;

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
		public _003CRelaxationCrossRoutine_003Ed__47(int _003C_003E1__state)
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
			//IL_012e: Expected I4, but got I8
			//IL_0151: Unknown result type (might be due to invalid IL or missing references)
			//IL_0156: Expected Obj, but got Unknown
			//IL_0166: Unknown result type (might be due to invalid IL or missing references)
			//IL_016b: Expected Obj, but got Unknown
			//IL_0292: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_00b1: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			MassageGaugeUI massageGaugeUI = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			float num = default;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_0107;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						float value0to = to - 100f;
						_003C_003E4__this.SetSleepFill(value0to, immediate: false, _003CsecondDuration_003E5__2);
						goto IL_00f8;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						_003C_003E4__this.SetGauge(massageGaugeUI.relaxationGauge, to, immediate: false, num);
						goto IL_00f8;
					}
				}
			}
			else
			{
				float num2 = from - 100f;
				_003C_003E1__state = -1;
				float num3 = from - to;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
				object obj2 = num2 & 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
				object obj3 = num3 & 0;
				object obj4 = obj2 / obj3;
				float num4 = (float)obj4 * duration;
				float num5 = duration - num4;
				_003CsecondDuration_003E5__2 = num5;
				if ((object)_003C_003E4__this != null)
				{
					if (!(from > to))
					{
						_003C_003E4__this.SetGauge(massageGaugeUI.relaxationGauge, 100f, immediate: false, num);
						WaitForSeconds waitForSeconds = new WaitForSeconds(num4);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						return true;
					}
					_003C_003E4__this.SetSleepFill(0f, immediate: false, num4);
					WaitForSeconds waitForSeconds2 = new WaitForSeconds(num4);
					_003C_003E2__current = waitForSeconds2;
					_003C_003E1__state = 1;
					return true;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_00f8:
			massageGaugeUI.relaxationCrossRoutine = null;
			goto IL_0107;
			IL_0107:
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
	private sealed class _003CSwapRelaxationLabel_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MassageGaugeUI _003C_003E4__this;

		public string key;

		private float _003Chalf_003E5__2;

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
		public _003CSwapRelaxationLabel_003Ed__56(int _003C_003E1__state)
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
			//IL_016d: Expected I4, but got I8
			//IL_01f4: Expected I4, but got Obj
			//IL_0043: Expected Obj, but got I4
			//IL_00c3: Expected I4, but got I8
			//IL_0080: Expected I4, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7254]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			MassageGaugeUI massageGaugeUI = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj == 1)
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this == null)
						{
							goto IL_01e6;
						}
						massageGaugeUI.relaxationLabelRoutine = null;
					}
					return false;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null && (object)massageGaugeUI.relaxationLabel != null)
				{
					massageGaugeUI.relaxationLabel.SetKey(key);
					IEnumerator enumerator = FadeText(massageGaugeUI.relaxationLabelText, massageGaugeUI.relaxationLabelAlpha, _003Chalf_003E5__2);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 2;
					return true;
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					IEnumerator enumerator2 = FadeText(duration: _003Chalf_003E5__2 = massageGaugeUI.relaxationLabelFadeDuration * 0.5f, text: massageGaugeUI.relaxationLabelText, targetAlpha: 0f);
					_003C_003E2__current = enumerator2;
					_003C_003E1__state = 1;
					return true;
				}
			}
			goto IL_01e6;
			IL_01e6:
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

	[SerializeField]
	private GaugeBar relaxationGauge;

	[SerializeField]
	private Image relaxationSleepFill;

	[SerializeField]
	private float relaxationSleepFillDuration;

	[SerializeField]
	private GaugeBar arousalGauge;

	[SerializeField]
	private GaugeBar ejaculationGauge;

	[SerializeField]
	private GaugeBar orgasmGauge;

	[Tooltip("S route gauge (Gauge/S), 0~100")]
	[SerializeField]
	private GaugeBar sGauge;

	[Tooltip("M route limit gauge, 0~100")]
	[SerializeField]
	private GaugeBar limitGauge;

	[Tooltip("M1 limit gauge (separate UI from the M route one), 0~100")]
	[SerializeField]
	private GaugeBar m1LimitGauge;

	[Tooltip("M route M gauge, 0~100")]
	[SerializeField]
	private GaugeBar mGauge;

	[Tooltip("M1 tolerance exp gauge (optional)")]
	[SerializeField]
	private GaugeBar toleranceGauge;

	[Tooltip("M1 tolerance level text (key tolerance_lv, 'Lv.' + level)")]
	[SerializeField]
	private LocalizedText toleranceLevelText;

	[Header("Sleep Danger")]
	[SerializeField]
	private Color sleepDangerColor;

	[Tooltip("Blinks per second")]
	[SerializeField]
	private float sleepDangerBlinkSpeed;

	private bool sleepDanger;

	private Color sleepFillBaseColor;

	private Coroutine relaxationSleepFillRoutine;

	private Coroutine relaxationCrossRoutine;

	private float shownRelaxation;

	[Header("Rage")]
	[Tooltip("Relaxation lost each time Arin gets angry (rage +1), from any cause")]
	[SerializeField]
	private float rageRelaxationLoss;

	[Header("Text")]
	[SerializeField]
	private TMP_Text rageText;

	[SerializeField]
	private TMP_Text affectionLevelText;

	[Header("Relaxation Label")]
	[Tooltip("The 'relaxation' label. Switches to 'sleep depth' with a fade while relaxation is 100 or higher")]
	[SerializeField]
	private LocalizedText relaxationLabel;

	[SerializeField]
	private float relaxationLabelFadeDuration;

	private Coroutine relaxationLabelRoutine;

	private bool? relaxationLabelShowsSleep;

	private Text relaxationLabelText;

	private float relaxationLabelAlpha;

	private bool sGaugeAnimating;

	private bool mGaugeAnimating;

	public static MassageGaugeUI Instance { get; private set; }

	public RectTransform RelaxationRect
	{
		get
		{
			RectTransform rectTransform;
			if (relaxationGauge != null)
			{
				if ((object)relaxationGauge != null)
				{
					Transform transform = relaxationGauge.transform;
					if ((object)transform == null)
					{
						goto IL_00ba;
					}
					bool flag = (object)transform.GetType() != typeof(RectTransform);
					rectTransform = null;
					if (!flag)
					{
						rectTransform = (RectTransform)transform;
					}
					if ((object)rectTransform != null)
					{
						goto IL_0104;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				}
				return (RectTransform)(object)new NullReferenceException();
			}
			goto IL_00ba;
			IL_00ba:
			rectTransform = null;
			goto IL_0104;
			IL_0104:
			return rectTransform;
		}
	}

	public RectTransform ArousalRect
	{
		get
		{
			RectTransform rectTransform;
			if (arousalGauge != null)
			{
				if ((object)arousalGauge != null)
				{
					Transform transform = arousalGauge.transform;
					if ((object)transform == null)
					{
						goto IL_00ba;
					}
					bool flag = (object)transform.GetType() != typeof(RectTransform);
					rectTransform = null;
					if (!flag)
					{
						rectTransform = (RectTransform)transform;
					}
					if ((object)rectTransform != null)
					{
						goto IL_0104;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				}
				return (RectTransform)(object)new NullReferenceException();
			}
			goto IL_00ba;
			IL_00ba:
			rectTransform = null;
			goto IL_0104;
			IL_0104:
			return rectTransform;
		}
	}

	public List<RectTransform> GetGaugeRects()
	{
		//IL_0052: Expected Obj, but got I4
		//IL_0157: Expected Obj, but got I4
		//IL_0087: Expected Obj, but got I4
		//IL_018c: Expected Obj, but got I4
		//IL_0245: Expected Obj, but got I4
		//IL_0289: Expected Obj, but got I4
		List<RectTransform> list = new List<RectTransform>();
		Component typeFromHandle;
		NullReferenceException ex;
		object obj;
		if (relaxationGauge != null)
		{
			typeFromHandle = relaxationGauge;
			bool flag = (object)relaxationGauge == null;
			obj = 0;
			if (!flag)
			{
				Transform transform = relaxationGauge.transform;
				bool flag2 = list == null;
				obj = 0;
				if (!flag2)
				{
					bool flag3 = (object)transform == null;
					RectTransform rectTransform = null;
					if (!flag3)
					{
						bool flag4 = (object)transform.GetType() != typeof(RectTransform);
						rectTransform = null;
						if (!flag4)
						{
							rectTransform = (RectTransform)transform;
						}
						bool flag5 = (object)rectTransform == null;
						obj = 0;
						ex = (NullReferenceException)(object)transform;
						typeFromHandle = (Component)(object)typeof(RectTransform);
						if (flag5)
						{
							goto IL_02a5;
						}
					}
					list.Add(rectTransform);
					goto IL_010a;
				}
			}
			goto IL_020f;
		}
		goto IL_010a;
		IL_020f:
		ex = new NullReferenceException();
		goto IL_02a5;
		IL_020a:
		return list;
		IL_010a:
		if (!(arousalGauge != null))
		{
			goto IL_020a;
		}
		typeFromHandle = arousalGauge;
		bool flag6 = (object)arousalGauge == null;
		obj = 0;
		Component typeFromHandle2;
		if (!flag6)
		{
			Transform transform2 = arousalGauge.transform;
			bool flag7 = list == null;
			obj = 0;
			if (!flag7)
			{
				bool flag8 = (object)transform2 == null;
				RectTransform item = null;
				if (!flag8)
				{
					bool flag9 = (object)transform2.GetType() != typeof(RectTransform);
					Transform transform3 = null;
					if (!flag9)
					{
						transform3 = transform2;
					}
					bool flag10 = (object)transform3 == null;
					item = (RectTransform)transform3;
					obj = 0;
					typeFromHandle2 = (Component)(object)typeof(RectTransform);
					if (flag10)
					{
						goto IL_02bd;
					}
				}
				list.Add(item);
				goto IL_020a;
			}
		}
		goto IL_020f;
		IL_02bd:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		List<RectTransform> result = default;
		return result;
		IL_02a5:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		typeFromHandle2 = typeFromHandle;
		goto IL_02bd;
	}

	public List<RectTransform> GetArousalRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		if (!(arousalGauge != null))
		{
			goto IL_00f3;
		}
		Component component = arousalGauge;
		NullReferenceException ex;
		if ((object)arousalGauge != null)
		{
			Transform transform = arousalGauge.transform;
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
					bool flag3 = (object)rectTransform == null;
					ex = (NullReferenceException)(object)transform;
					component = (Component)(object)typeof(RectTransform);
					if (flag3)
					{
						goto IL_0149;
					}
				}
				list.Add(rectTransform);
				goto IL_00f3;
			}
		}
		ex = new NullReferenceException();
		goto IL_0149;
		IL_00f3:
		return list;
		IL_0149:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		List<RectTransform> result = default;
		return result;
	}

	public List<RectTransform> GetStatRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		if (affectionLevelText != null)
		{
			if ((object)affectionLevelText != null)
			{
				RectTransform rectTransform = affectionLevelText.rectTransform;
				if (list != null)
				{
					list.Add(rectTransform);
					goto IL_0090;
				}
			}
			goto IL_011b;
		}
		goto IL_0090;
		IL_0090:
		if (!(rageText != null))
		{
			goto IL_0116;
		}
		if ((object)rageText != null)
		{
			RectTransform rectTransform2 = rageText.rectTransform;
			if (list != null)
			{
				list.Add(rectTransform2);
				goto IL_0116;
			}
		}
		goto IL_011b;
		IL_011b:
		return (List<RectTransform>)(object)new NullReferenceException();
		IL_0116:
		return list;
	}

	public unsafe void SetSleepDanger(bool on)
	{
		//IL_0081: Expected VT, but got F4
		//IL_005e: Expected VT, but got Ref
		if (relaxationSleepFill != null && sleepDanger != on)
		{
			if (!on)
			{
				object obj = default;
				relaxationSleepFill.color = (Color)(&obj);
			}
			else
			{
				sleepFillBaseColor = (Color)relaxationSleepFill.color.r;
			}
			sleepDanger = on;
		}
	}

	private unsafe void Update()
	{
		//IL_00d9: Expected VT, but got Ref
		if (sleepDanger)
		{
			float unscaledTime = Time.unscaledTime;
			float num = unscaledTime * sleepDangerBlinkSpeed;
			float num2 = num * (float)Math.PI;
			float num3 = num2 + num2;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
			float num4 = num3 + 1f;
			float num5 = num4 * 0.5f;
			if (0f > num5 || num5 > 1f)
			{
			}
			object obj = default;
			relaxationSleepFill.color = (Color)(&obj);
		}
	}

	private void Awake()
	{
		Instance = this;
		if (relaxationLabel != null)
		{
			Text component = relaxationLabel.GetComponent<Text>();
			relaxationLabelText = component;
			if (relaxationLabelText != null)
			{
				relaxationLabelAlpha = relaxationLabelText.color.a;
			}
		}
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Start()
	{
		RefreshAll(immediate: true);
	}

	public void RefreshAll(bool immediate = false, float duration = -1f)
	{
		//IL_026b: Expected F4, but got I4
		//IL_014d: Expected Obj, but got I4
		//IL_0416: Expected I, but got Obj
		//IL_043c: Expected Obj, but got I4
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		if (relaxationCrossRoutine != null)
		{
			StopCoroutine(relaxationCrossRoutine);
			relaxationCrossRoutine = null;
		}
		shownRelaxation = massageState.relaxation;
		if (!immediate && !(shownRelaxation < 0f))
		{
			if (shownRelaxation > 100f && 100f > massageState.relaxation)
			{
				goto IL_016a;
			}
			if (100f > shownRelaxation)
			{
				bool flag = massageState.relaxation < 100f;
				float num = massageState.relaxation - 100f;
				bool flag2 = num == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				object obj = flag4 & flag3;
				if (obj != null)
				{
					goto IL_016a;
				}
			}
		}
		bool flag5 = !(massageState.relaxation > 100f);
		float value = massageState.relaxation;
		if (!flag5)
		{
			value = 100f;
		}
		float duration2 = default;
		SetGauge(relaxationGauge, value, immediate, duration2);
		float num2 = massageState.relaxation - 100f;
		if (!(0f > num2))
		{
			if (num2 > 100f)
			{
				num2 = 100f;
			}
		}
		else
		{
			num2 = 0f;
		}
		SetSleepFill(num2, immediate, duration);
		goto IL_0270;
		IL_0270:
		bool flag6 = massageState.relaxation < 100f;
		bool asleep = !flag6;
		UpdateRelaxationLabel(asleep);
		SetGauge(arousalGauge, massageState.arousal, immediate, duration2);
		SetGauge(ejaculationGauge, massageState.ejaculation, immediate, duration2);
		SetGauge(orgasmGauge, massageState.orgasm, immediate, duration2);
		if (!sGaugeAnimating)
		{
			SetGauge(sGauge, massageState.sGauge, immediate, duration2);
		}
		GaugeBar gauge = (M1Massage.IsActive ? m1LimitGauge : limitGauge);
		float limit = massageState.limit;
		SetGauge(gauge, massageState.limit, immediate, duration2);
		bool flag7 = mGaugeAnimating;
		bool flag8 = immediate;
		if (!flag7)
		{
			limit = massageState.mGauge;
			SetGauge(mGauge, massageState.mGauge, immediate, duration2);
			flag8 = immediate;
		}
		if (rageText != null)
		{
			TMP_Text tMP_Text = rageText;
			if (massageState.rageCount < 3)
			{
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			object arg2 = default;
			string text = $"{arg}/{arg2}";
			nint num3 = (nint)tMP_Text;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v843 @ r8_v14 (Il2CppClass<TMPro.TMP_Text>)+558]");
			flag8 = false;
			tMP_Text.text = text;
			object obj2 = 3;
		}
		if (affectionLevelText != null)
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			int affectionLevel = MassageState.GetAffectionLevel(nowPlayer.affection);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg3 = default;
			string text2 = $"Lv.{arg3}";
			affectionLevelText.text = text2;
		}
		return;
		IL_016a:
		float duration3 = ((duration < 0f) ? relaxationSleepFillDuration : duration);
		_003CRelaxationCrossRoutine_003Ed__47 obj3 = new _003CRelaxationCrossRoutine_003Ed__47(0);
		obj3._003C_003E1__state = 0;
		obj3._003C_003E4__this = this;
		obj3.from = shownRelaxation;
		obj3.to = massageState.relaxation;
		obj3.duration = duration3;
		Coroutine coroutine = StartCoroutine(obj3);
		relaxationCrossRoutine = coroutine;
		goto IL_0270;
	}

	public void IncrementRage()
	{
		//IL_00ba: Expected F4, but got I4
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		int num = massageState.rageCount + 1;
		bool flag = num >= 4;
		int rageCount = 4;
		if (!flag)
		{
			rageCount = num;
		}
		massageState.rageCount = rageCount;
		float num2 = massageState.relaxation - rageRelaxationLoss;
		bool flag2 = !(0f < num2);
		float relaxation = 0f;
		if (!flag2)
		{
			relaxation = num2;
		}
		massageState.relaxation = relaxation;
		RefreshAll();
	}

	private void SetRelaxation(float value, bool immediate, float duration)
	{
		//IL_0254: Expected F4, but got I4
		//IL_0147: Expected Obj, but got I4
		if (relaxationCrossRoutine != null)
		{
			StopCoroutine(relaxationCrossRoutine);
			relaxationCrossRoutine = null;
		}
		shownRelaxation = value;
		if (!immediate && !(shownRelaxation < 0f))
		{
			if (shownRelaxation > 100f && 100f > value)
			{
				goto IL_0164;
			}
			if (100f > shownRelaxation)
			{
				bool flag = value < 100f;
				float num = value - 100f;
				bool flag2 = num == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				object obj = flag4 & flag3;
				if (obj != null)
				{
					goto IL_0164;
				}
			}
		}
		bool flag5 = !(value > 100f);
		float value2 = value;
		if (!flag5)
		{
			value2 = 100f;
		}
		float duration2 = default;
		SetGauge(relaxationGauge, value2, immediate, duration2);
		float num2 = value - 100f;
		if (!(0f > num2))
		{
			if (num2 > 100f)
			{
				num2 = 100f;
			}
		}
		else
		{
			num2 = 0f;
		}
		SetSleepFill(num2, immediate, duration);
		return;
		IL_0164:
		bool flag6 = !(duration < 0f);
		float duration3 = duration;
		if (!flag6)
		{
			duration3 = relaxationSleepFillDuration;
		}
		_003CRelaxationCrossRoutine_003Ed__47 obj2 = new _003CRelaxationCrossRoutine_003Ed__47(0);
		obj2._003C_003E1__state = 0;
		obj2._003C_003E4__this = this;
		obj2.from = shownRelaxation;
		obj2.to = value;
		obj2.duration = duration3;
		Coroutine coroutine = StartCoroutine(obj2);
		relaxationCrossRoutine = coroutine;
	}

	[IteratorStateMachine(typeof(_003CRelaxationCrossRoutine_003Ed__47))]
	private IEnumerator RelaxationCrossRoutine(float from, float to, float duration)
	{
		_003CRelaxationCrossRoutine_003Ed__47 obj = new _003CRelaxationCrossRoutine_003Ed__47(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.from = from;
		obj.to = to;
		obj.duration = duration;
		return obj;
	}

	public void SetTolerance(int level, float expRatio)
	{
		if (toleranceLevelText != null)
		{
			int num = default;
			string newSuffix = num.ToString();
			toleranceLevelText.SetKey("tolerance_lv", newSuffix);
		}
		if (toleranceGauge != null)
		{
			float value = expRatio * 100f;
			toleranceGauge.SetValue(value);
		}
	}

	public void AnimateLevelGauge(bool isM, float from, float amount, float duration, Action onLevelUp)
	{
		_003CLevelGaugeRoutine_003Ed__52 obj = new _003CLevelGaugeRoutine_003Ed__52(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		float duration2 = default;
		obj.duration = duration2;
		Action onLevelUp2 = default;
		obj.onLevelUp = onLevelUp2;
		obj.from = from;
		obj.amount = amount;
		obj.isM = isM;
		Coroutine coroutine = StartCoroutine(obj);
	}

	[IteratorStateMachine(typeof(_003CLevelGaugeRoutine_003Ed__52))]
	private IEnumerator LevelGaugeRoutine(bool isM, float from, float amount, float duration, Action onLevelUp)
	{
		_003CLevelGaugeRoutine_003Ed__52 obj = new _003CLevelGaugeRoutine_003Ed__52(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		float duration2 = default;
		obj.duration = duration2;
		Action onLevelUp2 = default;
		obj.onLevelUp = onLevelUp2;
		obj.from = from;
		obj.amount = amount;
		obj.isM = isM;
		return obj;
	}

	private void SetGauge(GaugeBar gauge, float value, bool immediate, float duration)
	{
		if (!(gauge != null))
		{
			return;
		}
		if (!immediate)
		{
			float num = default;
			if (num < 0f)
			{
				gauge.SetValue(value);
			}
			else
			{
				gauge.SetValue(value, num);
			}
		}
		else
		{
			gauge.SetValueImmediate(value);
		}
	}

	private void SetSleepFill(float value0to100, bool immediate, float duration)
	{
		//IL_0088: Expected F4, but got I4
		if (!(relaxationSleepFill != null))
		{
			return;
		}
		float num = value0to100 / 100f;
		if (!(0f > num))
		{
			if (num > 1f)
			{
				num = 1f;
			}
		}
		else
		{
			num = 0f;
		}
		if (relaxationSleepFillRoutine != null)
		{
			StopCoroutine(relaxationSleepFillRoutine);
			relaxationSleepFillRoutine = null;
		}
		if (!immediate)
		{
			bool flag = !(duration < 0f);
			float duration2 = duration;
			if (!flag)
			{
				duration2 = relaxationSleepFillDuration;
			}
			_003CAnimateSleepFill_003Ed__59 obj = new _003CAnimateSleepFill_003Ed__59(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = num;
			obj.duration = duration2;
			Coroutine coroutine = StartCoroutine(obj);
			relaxationSleepFillRoutine = coroutine;
		}
		else
		{
			relaxationSleepFill.fillAmount = num;
		}
	}

	private unsafe void UpdateRelaxationLabel(bool asleep)
	{
		//IL_0033: Expected Obj, but got VT
		//IL_003b: Unknown result type (might be due to invalid IL or missing references)
		//IL_0040: Expected Obj, but got Unknown
		//IL_0059: Unknown result type (might be due to invalid IL or missing references)
		//IL_005e: Expected Obj, but got Unknown
		//IL_0078: Expected Obj, but got I4
		//IL_009e: Expected VT, but got I4
		//IL_01a6: Invalid comparison between VT and I4
		//IL_0190: Expected VT, but got Ref
		if (!(relaxationLabel != null))
		{
			return;
		}
		object obj = (Nullable)relaxationLabelShowsSleep >> 8;
		object obj2 = obj - asleep;
		bool flag = obj2 == null;
		object obj3 = (Nullable)relaxationLabelShowsSleep & flag;
		bool flag2 = obj3 == null;
		object obj4 = !flag2;
		if (obj4 != null)
		{
			return;
		}
		bool? flag3 = asleep;
		relaxationLabelShowsSleep = (bool?)(object)0;
		string text = "sleep_depth";
		if (!asleep)
		{
			text = "relaxation";
		}
		bool flag4 = relaxationLabelShowsSleep == (object)0;
		if (relaxationLabelRoutine != null)
		{
			StopCoroutine(relaxationLabelRoutine);
		}
		if (!flag4 && isActiveAndEnabled)
		{
			_003CSwapRelaxationLabel_003Ed__56 obj5 = new _003CSwapRelaxationLabel_003Ed__56(0);
			obj5._003C_003E1__state = 0;
			obj5._003C_003E4__this = this;
			obj5.key = text;
			Coroutine coroutine = StartCoroutine(obj5);
			relaxationLabelRoutine = coroutine;
		}
		else
		{
			relaxationLabel.SetKey(text);
			if (relaxationLabelText != null)
			{
				Color color = relaxationLabelText.color;
				object obj6 = default;
				relaxationLabelText.color = (Color)(&obj6);
			}
		}
	}

	[IteratorStateMachine(typeof(_003CSwapRelaxationLabel_003Ed__56))]
	private IEnumerator SwapRelaxationLabel(string key)
	{
		_003CSwapRelaxationLabel_003Ed__56 obj = new _003CSwapRelaxationLabel_003Ed__56(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.key = key;
		return obj;
	}

	private unsafe void SetLabelAlpha(float alpha)
	{
		//IL_0046: Expected VT, but got Ref
		if (relaxationLabelText != null)
		{
			Color color = relaxationLabelText.color;
			object obj = default;
			relaxationLabelText.color = (Color)(&obj);
		}
	}

	[IteratorStateMachine(typeof(_003CFadeText_003Ed__58))]
	private static IEnumerator FadeText(Text text, float targetAlpha, float duration)
	{
		_003CFadeText_003Ed__58 obj = new _003CFadeText_003Ed__58(0);
		obj._003C_003E1__state = 0;
		obj.text = text;
		obj.targetAlpha = targetAlpha;
		obj.duration = duration;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CAnimateSleepFill_003Ed__59))]
	private IEnumerator AnimateSleepFill(float target, float duration)
	{
		_003CAnimateSleepFill_003Ed__59 obj = new _003CAnimateSleepFill_003Ed__59(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.target = target;
		obj.duration = duration;
		return obj;
	}

	public MassageGaugeUI()
	{
		//IL_0012: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45A90]");
		sleepDangerColor = (Color)0;
		relaxationSleepFillDuration = 0.3f;
		sleepDangerBlinkSpeed = 6f;
		shownRelaxation = -1f;
		rageRelaxationLoss = 20f;
		relaxationLabelFadeDuration = 0.4f;
		relaxationLabelAlpha = 1f;
	}
}
