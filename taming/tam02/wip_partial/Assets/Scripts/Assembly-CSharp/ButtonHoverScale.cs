using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

[RequireComponent(typeof(RectTransform))]
public class ButtonHoverScale : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[CompilerGenerated]
	private sealed class _003CScaleTo_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ButtonHoverScale _003C_003E4__this;

		public Vector3 target;

		private Vector3 _003Cstart_003E5__2;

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
		public _003CScaleTo_003Ed__14(int _003C_003E1__state)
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
			//IL_003b: Expected I4, but got I8
			//IL_00e8: Expected I4, but got I8
			//IL_021f: Expected I4, but got Obj
			//IL_009d: Expected VT, but got F4
			//IL_0206: Expected VT, but got Ref
			//IL_0196: Expected VT, but got Ref
			ButtonHoverScale buttonHoverScale = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null || (object)buttonHoverScale.rectTransform == null)
				{
					goto IL_0211;
				}
				Vector3 localScale = buttonHoverScale.rectTransform.localScale;
				_003Cstart_003E5__2 = (Vector3)localScale.x;
				_ = localScale.z;
				_003Ctimer_003E5__3 = 0f;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_020b;
				}
				_003C_003E1__state = -1;
			}
			Vector3 vector = default;
			if (0.05f > _003Ctimer_003E5__3)
			{
				float deltaTime = Time.deltaTime;
				float num = (_003Ctimer_003E5__3 = deltaTime + _003Ctimer_003E5__3);
				if ((object)_003C_003E4__this != null)
				{
					float num2 = num / 0.05f;
					if (0f > num2 || num2 > 1f)
					{
					}
					if ((object)buttonHoverScale.rectTransform != null)
					{
						buttonHoverScale.rectTransform.localScale = (Vector3)(&vector);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)_003C_003E4__this != null && (object)buttonHoverScale.rectTransform != null)
			{
				buttonHoverScale.rectTransform.localScale = (Vector3)(&vector);
				goto IL_020b;
			}
			goto IL_0211;
			IL_020b:
			return false;
			IL_0211:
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
	private Selectable selectable;

	[SerializeField]
	private float hoverScale = 1.1f;

	private RectTransform rectTransform;

	private Vector3 originalScale;

	private Vector3 currentTarget;

	private Coroutine scaleCoroutine;

	private bool isHovering;

	public void SetSelectable(Selectable target)
	{
		selectable = target;
	}

	public void SetHoverScale(float scale)
	{
		hoverScale = scale;
	}

	private void Awake()
	{
		//IL_0023: Expected VT, but got F4
		//IL_0032: Expected VT, but got F4
		RectTransform component = GetComponent<RectTransform>();
		rectTransform = component;
		Vector3 localScale = rectTransform.localScale;
		originalScale = (Vector3)localScale.x;
		currentTarget = (Vector3)localScale.x;
		_ = localScale.z;
		_ = localScale.z;
	}

	private void Update()
	{
		//IL_00c5: Expected F4, but got I
		//IL_015d: Expected Obj, but got VT
		//IL_0165: Unknown result type (might be due to invalid IL or missing references)
		//IL_016a: Expected Obj, but got Unknown
		if (!isHovering)
		{
			goto IL_00ab;
		}
		if (this.selectable != null)
		{
			Selectable selectable = this.selectable;
			if (!selectable.m_Interactable)
			{
				goto IL_00ab;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ButtonHoverScale)+40]");
		float num = 0f * hoverScale;
		Vector3 vector = default;
		Vector3 target = vector;
		float num2 = num;
		Vector3 vector2 = vector;
		goto IL_014e;
		IL_00ab:
		target = originalScale;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ButtonHoverScale)+40]");
		num2 = 0f;
		vector2 = originalScale;
		goto IL_014e;
		IL_014e:
		object obj = vector2 - currentTarget;
		object obj3 = default;
		object obj2 = obj3 - vector;
		float num3 = num2;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ButtonHoverScale)+4C]");
		float num4 = num3 - 0f;
		object obj4 = obj2 * obj2;
		object obj5 = obj * obj;
		float num5 = num4 * num4;
		object obj6 = obj4 + obj5;
		float num6 = (float)obj6 + num5;
		if (!(9.9999994E-11f > num6))
		{
			bool flag = scaleCoroutine == null;
			currentTarget = target;
			if (!flag)
			{
				StopCoroutine(scaleCoroutine);
			}
			_003CScaleTo_003Ed__14 obj7 = new _003CScaleTo_003Ed__14(0);
			obj7._003C_003E1__state = 0;
			obj7._003C_003E4__this = this;
			obj7.target = target;
			Coroutine coroutine = StartCoroutine(obj7);
			scaleCoroutine = coroutine;
		}
	}

	private unsafe void OnDisable()
	{
		//IL_0032: Expected VT, but got Ref
		isHovering = false;
		scaleCoroutine = null;
		if (rectTransform != null)
		{
			object obj = default;
			rectTransform.localScale = (Vector3)(&obj);
			currentTarget = originalScale;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ButtonHoverScale)+40]");
			_ = 0;
		}
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		isHovering = true;
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		isHovering = false;
	}

	[IteratorStateMachine(typeof(_003CScaleTo_003Ed__14))]
	private IEnumerator ScaleTo(Vector3 target)
	{
		//IL_0017: Expected VT, but got F4
		_003CScaleTo_003Ed__14 obj = new _003CScaleTo_003Ed__14(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.target = (Vector3)target.x;
		_ = target.z;
		return obj;
	}

	private bool IsInteractable()
	{
		//IL_0075: Expected I4, but got Obj
		if (this.selectable == null)
		{
			return true;
		}
		Selectable selectable = this.selectable;
		if ((object)this.selectable != null)
		{
			return selectable.m_Interactable;
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}
}
