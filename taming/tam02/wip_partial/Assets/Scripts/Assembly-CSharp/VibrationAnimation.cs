using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class VibrationAnimation : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CPlayVibrationAnimation_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public VibrationAnimation _003C_003E4__this;

		private int _003CcurrentIndex_003E5__2;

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
		public _003CPlayVibrationAnimation_003Ed__7(int _003C_003E1__state)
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
			//IL_0047: Expected I4, but got I8
			//IL_01ac: Expected I4, but got Obj
			//IL_0120: Expected Obj, but got I4
			//IL_012a: Unknown result type (might be due to invalid IL or missing references)
			//IL_012f: Expected I4, but got Unknown
			VibrationAnimation vibrationAnimation = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003CcurrentIndex_003E5__2 = _003C_003E1__state;
			}
			else if (_003C_003E1__state != 1)
			{
				return false;
			}
			_003C_003E1__state = -1;
			if ((object)_003C_003E4__this != null)
			{
				Sprite[] vibrationSprites = vibrationAnimation.vibrationSprites;
				if (vibrationAnimation.vibrationSprites != null)
				{
					int num = _003CcurrentIndex_003E5__2;
					if ((object)vibrationAnimation.targetImage != null)
					{
						vibrationAnimation.targetImage.sprite = vibrationSprites[num];
						Sprite[] vibrationSprites2 = vibrationAnimation.vibrationSprites;
						if (vibrationAnimation.vibrationSprites != null)
						{
							object obj = _003CcurrentIndex_003E5__2 + 1;
							int num2 = obj % vibrationSprites2.Length;
							_003CcurrentIndex_003E5__2 = num2;
							WaitForSeconds waitForSeconds = new WaitForSeconds(vibrationAnimation.switchInterval);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 1;
							return true;
						}
					}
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

	[Header("Sprites")]
	public Sprite[] vibrationSprites = new Sprite[3];

	[Header("Settings")]
	public float switchInterval = 0.1f;

	private Image targetImage;

	private Coroutine animationCoroutine;

	private void Awake()
	{
		Image component = GetComponent<Image>();
		targetImage = component;
	}

	private void OnEnable()
	{
		Sprite[] array = vibrationSprites;
		if (array.Length != 0)
		{
			_003CPlayVibrationAnimation_003Ed__7 obj = new _003CPlayVibrationAnimation_003Ed__7(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
			animationCoroutine = coroutine;
		}
	}

	private void OnDisable()
	{
		if (animationCoroutine != null)
		{
			StopCoroutine(animationCoroutine);
			animationCoroutine = null;
		}
	}

	[IteratorStateMachine(typeof(_003CPlayVibrationAnimation_003Ed__7))]
	private IEnumerator PlayVibrationAnimation()
	{
		_003CPlayVibrationAnimation_003Ed__7 obj = new _003CPlayVibrationAnimation_003Ed__7(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}
}
