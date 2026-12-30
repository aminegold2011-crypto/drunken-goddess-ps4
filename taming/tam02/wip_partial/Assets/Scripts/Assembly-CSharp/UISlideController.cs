using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

public class UISlideController : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CMoveUIObjects_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public UISlideController _003C_003E4__this;

		public Vector3 direction;

		private Vector3 _003CstartPos1_003E5__2;

		private Vector3 _003CstartPos2_003E5__3;

		private Vector3 _003CtargetPos1_003E5__4;

		private Vector3 _003CtargetPos2_003E5__5;

		private float _003Celapsed_003E5__6;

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
		public _003CMoveUIObjects_003Ed__7(int _003C_003E1__state)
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
			//IL_0193: Expected I4, but got I8
			//IL_0386: Expected I4, but got Obj
			//IL_0107: Expected Obj, but got I
			UISlideController uISlideController = _003C_003E4__this;
			Vector2 vector = default;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					uISlideController.isMoving = true;
					if ((object)uISlideController.uiObject1 != null)
					{
						Vector2 anchoredPosition = uISlideController.uiObject1.anchoredPosition;
						_003CstartPos1_003E5__2 = vector;
						_ = 0;
						if ((object)uISlideController.uiObject2 != null)
						{
							Vector2 anchoredPosition2 = uISlideController.uiObject2.anchoredPosition;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UISlideController+<MoveUIObjects>d__7)+30]");
							nint num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UISlideController+<MoveUIObjects>d__7)+3C]");
							object obj = num + 0;
							_003CstartPos2_003E5__3 = vector;
							_ = direction;
							_ = 0;
							_ = _003CstartPos1_003E5__2;
							_003CtargetPos1_003E5__4 = vector;
							_ = direction;
							_003CtargetPos2_003E5__5 = vector;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UISlideController+<MoveUIObjects>d__7)+30]");
							_ = 0;
							_003Celapsed_003E5__6 = 0f;
							goto IL_01b2;
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0386;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_01b2;
				}
			}
			goto IL_0378;
			IL_01b2:
			if (uISlideController.moveDuration > _003Celapsed_003E5__6)
			{
				float deltaTime = Time.deltaTime;
				float num2 = deltaTime + _003Celapsed_003E5__6;
				_ = _003CtargetPos1_003E5__4;
				_ = _003CstartPos1_003E5__2;
				_003Celapsed_003E5__6 = num2;
				float num3 = num2 / uISlideController.moveDuration;
				if (0f > num3 || !(num3 > 1f))
				{
				}
				if ((object)uISlideController.uiObject1 != null)
				{
					uISlideController.uiObject1.anchoredPosition = vector;
					_ = _003CtargetPos2_003E5__5;
					_ = _003CstartPos2_003E5__3;
					if (0f > num3 || num3 > 1f)
					{
					}
					if ((object)uISlideController.uiObject2 != null)
					{
						uISlideController.uiObject2.anchoredPosition = vector;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)uISlideController.uiObject1 != null)
			{
				uISlideController.uiObject1.anchoredPosition = vector;
				if ((object)uISlideController.uiObject2 != null)
				{
					uISlideController.uiObject2.anchoredPosition = vector;
					uISlideController.isMoving = false;
					goto IL_0386;
				}
			}
			goto IL_0378;
			IL_0378:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0386:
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

	[Header("UI Objects To Move")]
	public RectTransform uiObject1;

	public RectTransform uiObject2;

	[Header("Move Settings")]
	public float moveDistance = 200f;

	public float moveDuration = 1f;

	private bool isMoving;

	public void MoveLeft()
	{
		//IL_005b: Expected I, but got Obj
		if (!isMoving)
		{
			nint num = (nint)typeof(Vector3);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rax_v3 (Il2CppClass<UnityEngine.Vector3>)+B8]");
			nint num2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rcx_v3 (Il2CppStaticFields<UnityEngine.Vector3>)+44]");
			float num3 = 0f * moveDistance;
			_003CMoveUIObjects_003Ed__7 obj = new _003CMoveUIObjects_003Ed__7(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Vector3 direction = default;
			obj.direction = direction;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	public void MoveRight()
	{
		//IL_005b: Expected I, but got Obj
		if (!isMoving)
		{
			nint num = (nint)typeof(Vector3);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rax_v3 (Il2CppClass<UnityEngine.Vector3>)+B8]");
			nint num2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rcx_v3 (Il2CppStaticFields<UnityEngine.Vector3>)+38]");
			float num3 = 0f * moveDistance;
			_003CMoveUIObjects_003Ed__7 obj = new _003CMoveUIObjects_003Ed__7(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Vector3 direction = default;
			obj.direction = direction;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CMoveUIObjects_003Ed__7))]
	private IEnumerator MoveUIObjects(Vector3 direction)
	{
		//IL_0017: Expected VT, but got F4
		_003CMoveUIObjects_003Ed__7 obj = new _003CMoveUIObjects_003Ed__7(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.direction = (Vector3)direction.x;
		_ = direction.z;
		return obj;
	}
}
