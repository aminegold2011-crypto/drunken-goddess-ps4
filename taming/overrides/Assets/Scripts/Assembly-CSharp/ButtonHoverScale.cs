using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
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
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ButtonHoverScale buttonHoverScale = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this == null || buttonHoverScale.rectTransform == null)
				{
					goto IL_0211;
				}
				_003Cstart_003E5__2 = buttonHoverScale.rectTransform.localScale;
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
			if (_003Ctimer_003E5__3 < 0.05f)
			{
				_003Ctimer_003E5__3 += Time.deltaTime;
				float num = _003Ctimer_003E5__3;
				if (_003C_003E4__this == null)
				{
					goto IL_0211;
				}
				float num2 = num / 0.05f;
				float t = Mathf.Clamp01(num2);
				if (buttonHoverScale.rectTransform == null)
				{
					goto IL_0211;
				}
				float num3 = _003Cstart_003E5__2.x;
				float num4 = _003Cstart_003E5__2.y;
				float num5 = _003Cstart_003E5__2.z;
				buttonHoverScale.rectTransform.localScale = new Vector3(num3 + (target.x - num3) * t, num4 + (target.y - num4) * t, num5 + (target.z - num5) * t);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E4__this != null && buttonHoverScale.rectTransform != null)
			{
				buttonHoverScale.rectTransform.localScale = target;
				goto IL_020b;
			}
			goto IL_0211;
			IL_020b:
			return false;
			IL_0211:
			throw new NullReferenceException();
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

	[SerializeField]
	public Selectable selectable;

	[SerializeField]
	public float hoverScale = 1.1f;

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
		rectTransform = GetComponent<RectTransform>();
		originalScale = rectTransform.localScale;
		currentTarget = rectTransform.localScale;
	}

	private void Update()
	{
		bool flag = isHovering && (selectable == null || selectable.IsInteractable());
		Vector3 target = flag ? originalScale * hoverScale : originalScale;
		Vector3 delta = target - currentTarget;
		if (delta.x * delta.x + delta.y * delta.y + delta.z * delta.z > 9.9999994E-11f)
		{
			bool flag2 = scaleCoroutine == null;
			currentTarget = target;
			if (!flag2)
			{
				StopCoroutine(scaleCoroutine);
			}
			_003CScaleTo_003Ed__14 obj = new _003CScaleTo_003Ed__14(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = target;
			scaleCoroutine = StartCoroutine(obj);
		}
	}

	private void OnDisable()
	{
		isHovering = false;
		scaleCoroutine = null;
		if (rectTransform != null)
		{
			rectTransform.localScale = originalScale;
			currentTarget = originalScale;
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
		_003CScaleTo_003Ed__14 obj = new _003CScaleTo_003Ed__14(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.target = target;
		return obj;
	}

	private bool IsInteractable()
	{
		if (selectable == null)
		{
			return true;
		}
		return selectable.IsInteractable();
	}
}
