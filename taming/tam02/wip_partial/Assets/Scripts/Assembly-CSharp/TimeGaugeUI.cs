using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class TimeGaugeUI : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CAnimateFill_003Ed__33 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Image image;

		public float target;

		public TimeGaugeUI _003C_003E4__this;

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
		public _003CAnimateFill_003Ed__33(int _003C_003E1__state)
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
			//IL_0045: Expected I4, but got I8
			//IL_00b4: Expected I4, but got I8
			//IL_0219: Expected I4, but got Obj
			//IL_016c: Expected F4, but got I4
			TimeGaugeUI timeGaugeUI = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				Image image = this.image;
				_003C_003E1__state = -1;
				if ((object)this.image == null)
				{
					goto IL_020b;
				}
				_003Cstart_003E5__2 = image.m_FillAmount;
				_003Ctimer_003E5__3 = 0f;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0205;
				}
				_003C_003E1__state = -1;
			}
			if ((object)_003C_003E4__this != null)
			{
				if (timeGaugeUI.fillDuration > _003Ctimer_003E5__3)
				{
					float deltaTime = Time.deltaTime;
					float num = (_003Ctimer_003E5__3 = deltaTime + _003Ctimer_003E5__3) / timeGaugeUI.fillDuration;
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
					if ((object)this.image != null)
					{
						float num2 = target - _003Cstart_003E5__2;
						float num3 = num2 * num;
						float fillAmount = num3 + _003Cstart_003E5__2;
						this.image.fillAmount = fillAmount;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)this.image != null)
				{
					this.image.fillAmount = target;
					goto IL_0205;
				}
			}
			goto IL_020b;
			IL_020b:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0205:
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
	private sealed class _003CDrainRoutine_003Ed__27 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float minutes;

		public float duration;

		public TimeGaugeUI _003C_003E4__this;

		private float _003Capplied_003E5__2;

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
		public _003CDrainRoutine_003Ed__27(int _003C_003E1__state)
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
			//IL_0063: Expected I4, but got I8
			//IL_0192: Expected I4, but got Obj
			//IL_00eb: Expected F4, but got I4
			if (_003C_003E1__state == 0)
			{
				_003Capplied_003E5__2 = 0f;
			}
			else if (_003C_003E1__state != 1)
			{
				return false;
			}
			_003C_003E1__state = -1;
			if (!(duration > _003Ctimer_003E5__3))
			{
				if ((object)_003C_003E4__this != null)
				{
					float num = minutes - _003Capplied_003E5__2;
					_003C_003E4__this.Consume(num);
					return false;
				}
			}
			else
			{
				if (!Paused)
				{
					float deltaTime = Time.deltaTime;
					float num2 = deltaTime + _003Ctimer_003E5__3;
					_003Ctimer_003E5__3 = num2;
				}
				float num3 = _003Ctimer_003E5__3 / duration;
				if (!(0f > num3))
				{
					if (num3 > 1f)
					{
						num3 = 1f;
					}
				}
				else
				{
					num3 = 0f;
				}
				float num4 = num3 * minutes;
				if ((object)_003C_003E4__this != null)
				{
					float num5 = num4 - _003Capplied_003E5__2;
					_003C_003E4__this.Consume(num5);
					_003Capplied_003E5__2 = num4;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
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
	private sealed class _003CShakeRoutine_003Ed__35 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public TimeGaugeUI _003C_003E4__this;

		private float _003Ctimer_003E5__2;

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
		public _003CShakeRoutine_003Ed__35(int _003C_003E1__state)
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
			//IL_0038: Expected F4, but got I4
			//IL_006e: Expected I4, but got I8
			//IL_0195: Expected I4, but got Obj
			TimeGaugeUI timeGaugeUI = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003Ctimer_003E5__2 = _003C_003E1__state;
			}
			else if (_003C_003E1__state != 1)
			{
				return false;
			}
			_003C_003E1__state = -1;
			if ((object)_003C_003E4__this != null)
			{
				Vector2 anchoredPosition = default;
				if (timeGaugeUI.shakeDuration > _003Ctimer_003E5__2)
				{
					float deltaTime = Time.deltaTime;
					float num = (_003Ctimer_003E5__2 = deltaTime + _003Ctimer_003E5__2) * 70f;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
					if ((object)timeGaugeUI.rectTransform != null)
					{
						timeGaugeUI.rectTransform.anchoredPosition = anchoredPosition;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)timeGaugeUI.rectTransform != null)
				{
					timeGaugeUI.rectTransform.anchoredPosition = anchoredPosition;
					return false;
				}
			}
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

	[Header("Fill Images")]
	[SerializeField]
	private Image mainFill;

	[SerializeField]
	private Image previewFill;

	[SerializeField]
	private float fillDuration = 0.3f;

	[Header("Number Text")]
	[SerializeField]
	private Text numberText;

	[Header("Shake")]
	[SerializeField]
	private float shakeDuration = 0.35f;

	[SerializeField]
	private float shakeAmplitude = 12f;

	private const float Epsilon = 0.0001f;

	private RectTransform rectTransform;

	private Vector2 shakeOrigin;

	private Coroutine shakeRoutine;

	private Coroutine mainFillRoutine;

	private Coroutine previewFillRoutine;

	private float previewMinutes;

	private float committedMinutes;

	private MassageState State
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

	public static bool Paused { get; set; }

	private void Awake()
	{
		Transform transform = base.transform;
		RectTransform rectTransform;
		NullReferenceException ex;
		if ((object)transform == null)
		{
			this.rectTransform = null;
		}
		else
		{
			bool flag = (object)transform.GetType() != typeof(RectTransform);
			Transform transform2 = null;
			if (!flag)
			{
				transform2 = transform;
			}
			if ((object)transform2 == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				rectTransform = (RectTransform)transform;
				goto IL_016d;
			}
			this.rectTransform = (RectTransform)transform2;
			bool flag2 = (object)transform.GetType() != typeof(RectTransform);
			Transform transform3 = null;
			if (!flag2)
			{
				transform3 = transform;
			}
			bool flag3 = (object)transform3 == null;
			ex = (NullReferenceException)(object)transform;
			rectTransform = (RectTransform)(object)typeof(RectTransform);
			if (flag3)
			{
				goto IL_017c;
			}
		}
		rectTransform = this.rectTransform;
		if ((object)this.rectTransform != null)
		{
			Vector2 anchoredPosition = this.rectTransform.anchoredPosition;
			shakeOrigin = anchoredPosition;
			return;
		}
		goto IL_016d;
		IL_017c:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		return;
		IL_016d:
		ex = new NullReferenceException();
		goto IL_017c;
	}

	private void Start()
	{
		Refresh(immediate: true);
	}

	public void Reserve(float minutes)
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		float num = massageState.time - previewMinutes;
		float num2 = num - committedMinutes;
		if (!(0.0001f < num2))
		{
			if (shakeRoutine != null)
			{
				StopCoroutine(shakeRoutine);
			}
			_003CShakeRoutine_003Ed__35 obj = new _003CShakeRoutine_003Ed__35(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
			shakeRoutine = coroutine;
		}
		float num3 = minutes + previewMinutes;
		previewMinutes = num3;
		Refresh(immediate: false);
	}

	public int CountAffordable(float minutesEach, int count)
	{
		//IL_00e2: Expected I4, but got Obj
		//IL_00b3: Expected I4, but got F8
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if ((object)MassageStateManager.Instance != null)
		{
			MassageState massageState = massageStateManager.State;
			if (massageStateManager.State != null)
			{
				float num = massageState.time - committedMinutes;
				float num2 = num - 0.0001f;
				float num3 = num2 / minutesEach;
				double num4 = Math.Ceiling(num3);
				if (!(num4 < 0.0))
				{
					bool flag = !(num4 > (double)count);
					int result = (int)num4;
					if (!flag)
					{
						result = count;
					}
					return result;
				}
				return 0;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
	}

	public void ClearPreview()
	{
		previewMinutes = 0f;
		Refresh(immediate: false);
	}

	public void Commit(float minutes)
	{
		float num = minutes + committedMinutes;
		previewMinutes = 0f;
		committedMinutes = num;
		Refresh(immediate: false);
	}

	public void Drain(float minutes, float duration)
	{
		_003CDrainRoutine_003Ed__27 obj = new _003CDrainRoutine_003Ed__27(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.minutes = minutes;
		obj.duration = duration;
		Coroutine coroutine = StartCoroutine(obj);
	}

	[IteratorStateMachine(typeof(_003CDrainRoutine_003Ed__27))]
	private IEnumerator DrainRoutine(float minutes, float duration)
	{
		_003CDrainRoutine_003Ed__27 obj = new _003CDrainRoutine_003Ed__27(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.minutes = minutes;
		obj.duration = duration;
		return obj;
	}

	public void ConsumeRealtime(float seconds)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 2 Invalid \"Jump target not found in method: 0x1805D1300\"");
	}

	private void Consume(float minutes)
	{
		//IL_0059: Expected F4, but got I4
		//IL_00d7: Expected F4, but got I4
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		float num = massageState2.time - minutes;
		bool flag = !(0f < num);
		float time = 0f;
		if (!flag)
		{
			time = num;
		}
		massageState.time = time;
		float num2 = committedMinutes - minutes;
		bool flag2 = !(0f < num2);
		float num3 = 0f;
		if (!flag2)
		{
			num3 = num2;
		}
		committedMinutes = num3;
		Refresh(immediate: true);
	}

	private unsafe void Refresh(bool immediate)
	{
		//IL_014d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0152: Expected Ref, but got Unknown
		//IL_01bb: Unknown result type (might be due to invalid IL or missing references)
		//IL_01c0: Expected Ref, but got Unknown
		if (numberText != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			float num = massageState.time * 60f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul edi\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul edi\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			object arg2 = default;
			string text = $"{arg:00}:{arg2:00}";
			numberText.text = text;
		}
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2.State;
		if (0f < massageState2.totalTime)
		{
			MassageStateManager massageStateManager3 = MassageStateManager.Instance;
			MassageState massageState3 = massageStateManager3.State;
			float num2 = massageState3.time / massageState2.totalTime;
			float percent = num2 * 100f;
			MassageStateManager massageStateManager4 = MassageStateManager.Instance;
			MassageState massageState4 = massageStateManager4.State;
			ref Coroutine routine = ref *(Coroutine*)(this + 104);
			float num3 = massageState4.time - previewMinutes;
			float num4 = num3 - committedMinutes;
			float num5 = num4 / massageState2.totalTime;
			float percent2 = num5 * 100f;
			bool immediate2 = default;
			SetFill(previewFill, ref routine, percent, immediate2);
			SetFill(mainFill, ref *(Coroutine*)(this + 96), percent2, immediate2);
		}
	}

	private void UpdateNumber()
	{
		if (numberText != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			float num = massageState.time * 60f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul edi\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul edi\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			object arg2 = default;
			string text = $"{arg:00}:{arg2:00}";
			numberText.text = text;
		}
	}

	private unsafe void SetFill(Image image, ref Coroutine routine, float percent, bool immediate)
	{
		//IL_00bf: Expected F4, but got I4
		if (!(image != null))
		{
			return;
		}
		if (routine != null)
		{
			StopCoroutine(routine);
			ref Coroutine reference = ref *(Coroutine*)null;
		}
		float num = percent / 100f;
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
		object obj = default;
		if (obj == null)
		{
			_003CAnimateFill_003Ed__33 obj2 = new _003CAnimateFill_003Ed__33(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			obj2.image = image;
			obj2.target = num;
			Coroutine coroutine = StartCoroutine(obj2);
			ref Coroutine reference = ref *(Coroutine*)coroutine;
		}
		else
		{
			image.fillAmount = num;
		}
	}

	[IteratorStateMachine(typeof(_003CAnimateFill_003Ed__33))]
	private IEnumerator AnimateFill(Image image, float target)
	{
		_003CAnimateFill_003Ed__33 obj = new _003CAnimateFill_003Ed__33(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.image = image;
		obj.target = target;
		return obj;
	}

	private void Shake()
	{
		if (shakeRoutine != null)
		{
			StopCoroutine(shakeRoutine);
		}
		_003CShakeRoutine_003Ed__35 obj = new _003CShakeRoutine_003Ed__35(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj);
		shakeRoutine = coroutine;
	}

	[IteratorStateMachine(typeof(_003CShakeRoutine_003Ed__35))]
	private IEnumerator ShakeRoutine()
	{
		_003CShakeRoutine_003Ed__35 obj = new _003CShakeRoutine_003Ed__35(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}
}
