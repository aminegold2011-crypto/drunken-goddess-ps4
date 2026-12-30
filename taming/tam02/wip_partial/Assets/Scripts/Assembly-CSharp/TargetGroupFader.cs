using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

[RequireComponent(typeof(CanvasGroup))]
public class TargetGroupFader : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CFadeTo_003Ed__8 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public TargetGroupFader _003C_003E4__this;

		public float target;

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
		public _003CFadeTo_003Ed__8(int _003C_003E1__state)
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
			//IL_0261: Expected I4, but got Obj
			//IL_01ab: Expected F4, but got I4
			TargetGroupFader targetGroupFader = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null && (object)targetGroupFader.canvasGroup != null)
				{
					float alpha = targetGroupFader.canvasGroup.alpha;
					_003Cstart_003E5__2 = alpha;
					_003Ctimer_003E5__3 = 0f;
					goto IL_00f8;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_024d;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_00f8;
				}
			}
			goto IL_0253;
			IL_024d:
			return false;
			IL_0253:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_00f8:
			if (targetGroupFader.fadeDuration > _003Ctimer_003E5__3)
			{
				float deltaTime = Time.deltaTime;
				float num = (_003Ctimer_003E5__3 = deltaTime + _003Ctimer_003E5__3) / targetGroupFader.fadeDuration;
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
				if ((object)targetGroupFader.canvasGroup != null)
				{
					float num2 = target - _003Cstart_003E5__2;
					float num3 = num2 * num;
					float alpha2 = num3 + _003Cstart_003E5__2;
					targetGroupFader.canvasGroup.alpha = alpha2;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)targetGroupFader.canvasGroup != null)
			{
				targetGroupFader.canvasGroup.alpha = target;
				goto IL_024d;
			}
			goto IL_0253;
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
	private sealed class _003CShowRoutine_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public TargetGroupFader _003C_003E4__this;

		public float delay;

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
		public _003CShowRoutine_003Ed__7(int _003C_003E1__state)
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
			//IL_0084: Expected I4, but got I8
			//IL_0265: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0070: Expected I4, but got I8
			//IL_005b: Expected I4, but got I8
			TargetGroupFader targetGroupFader = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			bool result;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					bool flag2 = (nint)obj != 1;
					result = false;
					if (!flag2)
					{
						_003C_003E1__state = -1;
						return false;
					}
					goto IL_028e;
				}
				_003C_003E1__state = -1;
				goto IL_0162;
			}
			_003C_003E1__state = -1;
			if ((object)_003C_003E4__this != null && (object)targetGroupFader.canvasGroup != null)
			{
				targetGroupFader.canvasGroup.alpha = 0f;
				if ((object)targetGroupFader.canvasGroup != null)
				{
					targetGroupFader.canvasGroup.interactable = false;
					if ((object)targetGroupFader.canvasGroup != null)
					{
						targetGroupFader.canvasGroup.blocksRaycasts = false;
						if (!(delay > 0f))
						{
							goto IL_0162;
						}
						WaitForSeconds waitForSeconds = new WaitForSeconds(delay);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			goto IL_0257;
			IL_0257:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0162:
			if ((object)_003C_003E4__this != null && (object)targetGroupFader.canvasGroup != null)
			{
				targetGroupFader.canvasGroup.interactable = true;
				if ((object)targetGroupFader.canvasGroup != null)
				{
					targetGroupFader.canvasGroup.blocksRaycasts = true;
					IEnumerator enumerator = _003C_003E4__this.FadeTo(1f);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 2;
					result = true;
					goto IL_028e;
				}
			}
			goto IL_0257;
			IL_028e:
			return result;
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
	private float fadeDuration = 0.4f;

	private CanvasGroup canvasGroup;

	private Coroutine routine;

	private void Awake()
	{
		CanvasGroup component = GetComponent<CanvasGroup>();
		canvasGroup = component;
		if (routine != null)
		{
			StopCoroutine(routine);
			routine = null;
		}
		canvasGroup.alpha = 0f;
		canvasGroup.interactable = false;
		canvasGroup.blocksRaycasts = false;
	}

	public void ResetHidden()
	{
		if (routine != null)
		{
			StopCoroutine(routine);
			routine = null;
		}
		canvasGroup.alpha = 0f;
		canvasGroup.interactable = false;
		canvasGroup.blocksRaycasts = false;
	}

	public void Show(float delay = 0f)
	{
		if (routine != null)
		{
			StopCoroutine(routine);
		}
		_003CShowRoutine_003Ed__7 obj = new _003CShowRoutine_003Ed__7(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.delay = delay;
		Coroutine coroutine = StartCoroutine(obj);
		routine = coroutine;
	}

	public void Hide()
	{
		if (routine != null)
		{
			StopCoroutine(routine);
		}
		canvasGroup.interactable = false;
		canvasGroup.blocksRaycasts = false;
		IEnumerator enumerator = FadeTo(0f);
		Coroutine coroutine = StartCoroutine(enumerator);
		routine = coroutine;
	}

	[IteratorStateMachine(typeof(_003CShowRoutine_003Ed__7))]
	private IEnumerator ShowRoutine(float delay)
	{
		_003CShowRoutine_003Ed__7 obj = new _003CShowRoutine_003Ed__7(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.delay = delay;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CFadeTo_003Ed__8))]
	private IEnumerator FadeTo(float target)
	{
		_003CFadeTo_003Ed__8 obj = new _003CFadeTo_003Ed__8(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.target = target;
		return obj;
	}
}
