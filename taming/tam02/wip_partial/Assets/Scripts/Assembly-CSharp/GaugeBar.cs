using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class GaugeBar : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CAnimateFill_003Ed__11 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public GaugeBar _003C_003E4__this;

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
		public _003CAnimateFill_003Ed__11(int _003C_003E1__state)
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
			GaugeBar gaugeBar = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					Image fillImage = gaugeBar.fillImage;
					if ((object)gaugeBar.fillImage != null)
					{
						_003Cstart_003E5__2 = fillImage.m_FillAmount;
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
					if ((object)gaugeBar.fillImage != null)
					{
						float num3 = target - _003Cstart_003E5__2;
						float num4 = num3 * num2;
						float fillAmount = num4 + _003Cstart_003E5__2;
						gaugeBar.fillImage.fillAmount = fillAmount;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)_003C_003E4__this != null && (object)gaugeBar.fillImage != null)
			{
				gaugeBar.fillImage.fillAmount = target;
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
	private sealed class _003CPunchRoutine_003Ed__10 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public GaugeBar _003C_003E4__this;

		private float _003Ct_003E5__2;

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
		public _003CPunchRoutine_003Ed__10(int _003C_003E1__state)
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
			//IL_01e5: Expected I4, but got I8
			//IL_03d3: Unknown result type (might be due to invalid IL or missing references)
			//IL_03d8: Expected VT, but got Unknown
			//IL_03e1: Expected Ref, but got VT
			//IL_03f3: Unknown result type (might be due to invalid IL or missing references)
			//IL_03f8: Expected VT, but got Unknown
			//IL_006c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0071: Expected VT, but got Unknown
			//IL_0091: Unknown result type (might be due to invalid IL or missing references)
			//IL_0096: Expected VT, but got Unknown
			//IL_00ae: Expected native int or pointer, but got VT
			//IL_0436: Expected Obj, but got I
			//IL_023f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0244: Expected VT, but got Unknown
			//IL_024d: Expected Ref, but got VT
			//IL_00e1: Expected Obj, but got I
			//IL_026f: Expected Ref, but got VT
			//IL_045e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0463: Expected VT, but got Unknown
			//IL_0473: Expected Obj, but got I
			//IL_047c: Expected Ref, but got VT
			//IL_02b8: Unknown result type (might be due to invalid IL or missing references)
			//IL_02bd: Expected VT, but got Unknown
			//IL_010e: Expected Obj, but got I
			//IL_0496: Unknown result type (might be due to invalid IL or missing references)
			//IL_049b: Expected Obj, but got Unknown
			//IL_02eb: Expected Obj, but got I
			//IL_0537: Expected I4, but got Obj
			//IL_0144: Unknown result type (might be due to invalid IL or missing references)
			//IL_0149: Expected Obj, but got Unknown
			//IL_015c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0161: Expected VT, but got Unknown
			//IL_016a: Unknown result type (might be due to invalid IL or missing references)
			//IL_016f: Expected VT, but got Unknown
			//IL_0177: Expected F4, but got Obj
			//IL_0190: Expected native int or pointer, but got VT
			//IL_0318: Expected Obj, but got I
			//IL_0323: Unknown result type (might be due to invalid IL or missing references)
			//IL_0328: Expected VT, but got Unknown
			//IL_0331: Expected Ref, but got VT
			//IL_038a: Expected F4, but got I4
			//IL_03a0: Unknown result type (might be due to invalid IL or missing references)
			//IL_03a5: Expected Obj, but got Unknown
			Component component = _003C_003E4__this;
			object obj = default;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+40]");
				if ((nint)0 == _003C_003E1__state)
				{
					Transform transform = _003C_003E4__this.transform;
					Vector3 localScale = transform.localScale;
					Vector3 value = (Vector3)(obj - 96);
					float x = localScale.x;
					_ = localScale.z;
					Vector3? vector = (Vector3?)(object)(obj - 48);
					_ = 0;
					_ = localScale.x;
					*(Vector3?*)(nint)vector = value;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-30]");
					_ = 0;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+50]");
				if ((nint)0 == 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+20]");
					if ((UnityEngine.Object)0 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+20]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+20]");
						if ((nint)0 == 0)
						{
							NullReferenceException ex = new NullReferenceException();
							return (byte)(int)ex != 0;
						}
						object obj3 = obj2;
						object obj4 = obj - 48;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v573 @ r8_v24+298] (should have been resolved before IL gen)");
						Color value2 = (Color)(obj - 48);
						Color? color = (Color?)(object)(obj - 80);
						object obj5 = default;
						float x = (float)obj5;
						_ = 0;
						_ = 0;
						*(Color?*)(nint)color = value2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-50]");
						_ = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
						_ = 0;
					}
				}
				_003Ct_003E5__2 = 0f;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_04b7;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
			}
			if (0.35f > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / 0.35f;
				Transform transform2 = _003C_003E4__this.transform;
				Vector3? vector2 = (Vector3?)(object)(_003C_003E4__this + 64);
				Vector3 value3 = ((Vector3?*)vector2)->Value;
				float num3 = num2 * (float)Math.PI;
				Vector3 value4 = ((Vector3?*)vector2)->Value;
				float num4 = num3 * 0.12f;
				float num5 = num4 + 1f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-58]");
				float num6 = 0f * num5;
				Vector3 localScale2 = (Vector3)(obj - 96);
				transform2.localScale = localScale2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+20]");
				if ((UnityEngine.Object)0 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+20]");
					object obj6 = 0;
					Color? color2 = (Color?)(object)(_003C_003E4__this + 80);
					Color value5 = ((Color?*)color2)->Value;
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-4C]");
					float num7 = 0f - 1f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-48]");
					float num8 = 0f - 1f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-44]");
					float num9 = 0f - 1f;
					float num10 = num7 * num2;
					float num11 = num8 * num2;
					float num12 = num9 * num2;
					float num13 = num10 + 1f;
					float num14 = num11 + 1f;
					float num15 = num12 + 1f;
					object obj7 = obj6;
					object obj8 = obj - 48;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v731 @ r8_v14+2A8] (should have been resolved before IL gen)");
				}
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			Transform transform3 = _003C_003E4__this.transform;
			Vector3? vector3 = (Vector3?)(object)(_003C_003E4__this + 64);
			Vector3 value6 = ((Vector3?*)vector3)->Value;
			Vector3 localScale3 = (Vector3)(obj - 80);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-58]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-60]");
			_ = 0;
			transform3.localScale = localScale3;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+20]");
			if ((UnityEngine.Object)0 != null)
			{
				Color? color3 = (Color?)(object)(_003C_003E4__this + 80);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rbx_v1 (UnityEngine.Component)+20]");
				object obj9 = 0;
				Color value7 = ((Color?*)color3)->Value;
				object obj10 = obj9;
				object obj11 = obj - 48;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-30]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v692 @ r8_v7+2A8] (should have been resolved before IL gen)");
			}
			_ = 0;
			goto IL_04b7;
			IL_04b7:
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

	[SerializeField]
	private Image fillImage;

	[SerializeField]
	private float fillDuration = 0.3f;

	private Coroutine fillCoroutine;

	private Coroutine punchRoutine;

	private Vector3? restScale;

	private Color? restFillColor;

	public void SetValueImmediate(float value0to100)
	{
		//IL_00b0: Expected F4, but got I4
		if (fillCoroutine != null)
		{
			StopCoroutine(fillCoroutine);
			fillCoroutine = null;
		}
		if (!(fillImage != null))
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
		fillImage.fillAmount = num;
	}

	public void SetValue(float value0to100)
	{
		//IL_0088: Expected F4, but got I4
		if (!(fillImage != null))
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
		if (fillCoroutine != null)
		{
			StopCoroutine(fillCoroutine);
		}
		if (0f < fillDuration && isActiveAndEnabled)
		{
			_003CAnimateFill_003Ed__11 obj = new _003CAnimateFill_003Ed__11(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = num;
			obj.duration = fillDuration;
			Coroutine coroutine = StartCoroutine(obj);
			fillCoroutine = coroutine;
		}
		else
		{
			fillImage.fillAmount = num;
		}
	}

	public void SetValue(float value0to100, float duration)
	{
		//IL_0088: Expected F4, but got I4
		if (!(fillImage != null))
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
		if (fillCoroutine != null)
		{
			StopCoroutine(fillCoroutine);
		}
		if (0f < duration && isActiveAndEnabled)
		{
			_003CAnimateFill_003Ed__11 obj = new _003CAnimateFill_003Ed__11(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = num;
			obj.duration = duration;
			Coroutine coroutine = StartCoroutine(obj);
			fillCoroutine = coroutine;
		}
		else
		{
			fillImage.fillAmount = num;
		}
	}

	public void Punch()
	{
		if (isActiveAndEnabled)
		{
			if (punchRoutine != null)
			{
				StopCoroutine(punchRoutine);
			}
			_003CPunchRoutine_003Ed__10 obj = new _003CPunchRoutine_003Ed__10(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
			punchRoutine = coroutine;
		}
	}

	[IteratorStateMachine(typeof(_003CPunchRoutine_003Ed__10))]
	private IEnumerator PunchRoutine()
	{
		_003CPunchRoutine_003Ed__10 obj = new _003CPunchRoutine_003Ed__10(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CAnimateFill_003Ed__11))]
	private IEnumerator AnimateFill(float target, float duration)
	{
		_003CAnimateFill_003Ed__11 obj = new _003CAnimateFill_003Ed__11(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.target = target;
		obj.duration = duration;
		return obj;
	}
}
