using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using UnityEngine;

public class PCPowerToggle : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CPlayPowerOnNextFrame_003Ed__4 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public PCPowerToggle _003C_003E4__this;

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
		public _003CPlayPowerOnNextFrame_003Ed__4(int _003C_003E1__state)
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
			//IL_005d: Expected I4, but got I8
			//IL_0177: Expected I4, but got Obj
			//IL_00b3: Expected F4, but got I
			//IL_010d: Expected F4, but got I
			Component component = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				Sequence s = DOTween.Sequence();
				if ((object)_003C_003E4__this == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				Transform transform = _003C_003E4__this.transform;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+20]");
				TweenerCore<Vector3, Vector3, VectorOptions> t = transform.DOScaleX(1f, 0f);
				TweenerCore<Vector3, Vector3, VectorOptions> t2 = t.SetEase(Ease.OutQuad);
				Sequence s2 = s.Append(t2);
				Transform transform2 = _003C_003E4__this.transform;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+24]");
				TweenerCore<Vector3, Vector3, VectorOptions> t3 = transform2.DOScaleY(1f, 0f);
				TweenerCore<Vector3, Vector3, VectorOptions> t4 = t3.SetEase(Ease.OutBack);
				Sequence t5 = s2.Append(t4);
				Transform transform3 = _003C_003E4__this.transform;
				Sequence sequence = t5.SetTarget(transform3);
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

	[SerializeField]
	private float lineDuration = 0.12f;

	[SerializeField]
	private float expandDuration = 0.15f;

	private const float MinScale = 0.05f;

	public unsafe void PowerOn()
	{
		//IL_0060: Expected VT, but got Ref
		Transform target = base.transform;
		int num = target.DOKill();
		StopAllCoroutines();
		GameObject gameObject = base.gameObject;
		gameObject.SetActive(value: true);
		Transform transform = base.transform;
		object obj = default;
		transform.localScale = (Vector3)(&obj);
		_003CPlayPowerOnNextFrame_003Ed__4 obj2 = new _003CPlayPowerOnNextFrame_003Ed__4(0);
		obj2._003C_003E1__state = 0;
		obj2._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj2);
	}

	[IteratorStateMachine(typeof(_003CPlayPowerOnNextFrame_003Ed__4))]
	private IEnumerator PlayPowerOnNextFrame()
	{
		_003CPlayPowerOnNextFrame_003Ed__4 obj = new _003CPlayPowerOnNextFrame_003Ed__4(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public unsafe void PowerOff()
	{
		//IL_0188: Expected VT, but got Ref
		GameObject gameObject = base.gameObject;
		if (gameObject.activeInHierarchy)
		{
			Transform target = base.transform;
			int num = target.DOKill();
			StopAllCoroutines();
			Sequence s = DOTween.Sequence();
			Transform target2 = base.transform;
			TweenerCore<Vector3, Vector3, VectorOptions> t = target2.DOScaleY(0.05f, expandDuration);
			TweenerCore<Vector3, Vector3, VectorOptions> t2 = t.SetEase(Ease.InCubic);
			Sequence s2 = s.Append(t2);
			Transform target3 = base.transform;
			TweenerCore<Vector3, Vector3, VectorOptions> t3 = target3.DOScaleX(0.05f, lineDuration);
			TweenerCore<Vector3, Vector3, VectorOptions> t4 = t3.SetEase(Ease.InQuad);
			Sequence t5 = s2.Append(t4);
			TweenCallback action = () =>
			{
				//IL_001c: Expected VT, but got Ref
				Transform transform2 = base.transform;
				object obj2 = default;
				transform2.localScale = (Vector3)(&obj2);
				GameObject gameObject3 = base.gameObject;
				gameObject3.SetActive(value: false);
			};
			Sequence t6 = t5.OnComplete(action);
			Transform target4 = base.transform;
			Sequence sequence = t6.SetTarget(target4);
		}
		else
		{
			Transform target5 = base.transform;
			int num2 = target5.DOKill();
			Transform transform = base.transform;
			object obj = default;
			transform.localScale = (Vector3)(&obj);
			GameObject gameObject2 = base.gameObject;
			gameObject2.SetActive(value: false);
		}
	}
}
