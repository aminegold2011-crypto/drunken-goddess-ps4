using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class ArinBlinkController : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CBlinkLoop_003Ed__16 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinBlinkController _003C_003E4__this;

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
		public _003CBlinkLoop_003Ed__16(int _003C_003E1__state)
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
			int num = _003C_003E1__state;
			if (_003C_003E1__state <= 5)
			{
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v46 @ rdx_v1+3FCD6C+v29 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v48 @ rcx_v3 (should have been resolved before IL gen)");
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

	[Header("Arin Eye Images")]
	[SerializeField]
	private GameObject arinBase;

	[SerializeField]
	private GameObject arinEyeOn;

	[SerializeField]
	private GameObject arinEyeOff;

	[Header("Arin Clothes")]
	[SerializeField]
	private Image arinClothes;

	[Header("Seasonal Clothes Sprites")]
	[SerializeField]
	private Sprite springClothes;

	[SerializeField]
	private Sprite summerClothes;

	[SerializeField]
	private Sprite autumnClothes;

	[SerializeField]
	private Sprite winterClothes;

	[Header("Blink Settings")]
	[SerializeField]
	private float blinkInterval = 4f;

	[SerializeField]
	private float blinkDuration = 0.1f;

	private Coroutine blinkCoroutine;

	private void OnEnable()
	{
		bool flag = arinClothes == null;
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 52 Invalid \"Jump target not found in method: 0x1803EE61C\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 81 Invalid \"Jump target not found in method: 0x1803EE6C6\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 93 Invalid \"Jump target not found in method: 0x1803EE6C6\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 109 Invalid \"Jump target not found in method: 0x1803EE603\"");
	}

	private void SetSeasonalClothes()
	{
		bool flag = arinClothes == null;
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 52 Invalid \"Jump target not found in method: 0x1803EE8AC\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 81 Invalid \"Jump target not found in method: 0x1803EE8B7\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 93 Invalid \"Jump target not found in method: 0x1803EE8B7\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 109 Invalid \"Jump target not found in method: 0x1803EE897\"");
	}

	private void OnDisable()
	{
		if (blinkCoroutine != null)
		{
			StopCoroutine(blinkCoroutine);
			blinkCoroutine = null;
		}
	}

	public void StartBlinking()
	{
		if (blinkCoroutine != null)
		{
			StopCoroutine(blinkCoroutine);
			blinkCoroutine = null;
		}
		SetEyeState(eyeOpen: true);
		_003CBlinkLoop_003Ed__16 obj = new _003CBlinkLoop_003Ed__16(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj);
		blinkCoroutine = coroutine;
	}

	public void StopBlinking()
	{
		if (blinkCoroutine != null)
		{
			StopCoroutine(blinkCoroutine);
			blinkCoroutine = null;
		}
	}

	[IteratorStateMachine(typeof(_003CBlinkLoop_003Ed__16))]
	private IEnumerator BlinkLoop()
	{
		_003CBlinkLoop_003Ed__16 obj = new _003CBlinkLoop_003Ed__16(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private void SetEyeState(bool eyeOpen)
	{
		if (arinEyeOn != null)
		{
			arinEyeOn.SetActive(eyeOpen);
		}
		if (arinEyeOff != null)
		{
			bool active = (byte)((eyeOpen ? 1u : 0u) ^ 1u) != 0;
			arinEyeOff.SetActive(active);
		}
	}
}
