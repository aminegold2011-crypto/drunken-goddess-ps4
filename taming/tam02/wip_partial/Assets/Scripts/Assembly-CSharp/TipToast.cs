using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class TipToast : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CShowRoutine_003Ed__15 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public TipToast _003C_003E4__this;

		private float _003Cstart_003E5__2;

		private float _003Ct_003E5__3;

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
		public _003CShowRoutine_003Ed__15(int _003C_003E1__state)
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
			//IL_02c4: Expected I4, but got I8
			//IL_0525: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_026d: Expected I4, but got I8
			//IL_02fa: Expected Obj, but got I
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_035f: Expected F4, but got I4
			//IL_00a6: Expected I4, but got I8
			//IL_0584: Invalid comparison between I and F4
			//IL_034d: Expected Obj, but got I
			//IL_0485: Expected Obj, but got I
			//IL_00c8: Invalid comparison between I and F4
			//IL_006e: Expected I4, but got I8
			//IL_04f3: Expected F4, but got I
			//IL_037b: Expected Obj, but got I
			//IL_01a9: Expected Obj, but got I
			//IL_00f6: Expected Obj, but got I
			//IL_04dd: Expected Obj, but got I
			//IL_0406: Expected F4, but got I4
			//IL_0201: Expected Obj, but got I
			//IL_0452: Expected Obj, but got I
			//IL_0176: Expected Obj, but got I
			Component component = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 != 1)
						{
							goto IL_0250;
						}
						_003C_003E1__state = -1;
						float deltaTime = Time.deltaTime;
						float num = deltaTime + _003Ct_003E5__3;
						_003Ct_003E5__3 = num;
					}
					else
					{
						_003C_003E1__state = -1;
						_003Ct_003E5__3 = 0f;
					}
					if ((object)_003C_003E4__this != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+38]");
						if (0f > _003Ct_003E5__3)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
							if ((UnityEngine.Object)0 != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
								if ((nint)0 == 0)
								{
									goto IL_0517;
								}
								float num2 = _003Ct_003E5__3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+38]");
								float num3 = num2 / 0f;
								float alpha = 1f - num3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
								((CanvasGroup)0).alpha = alpha;
							}
							_003C_003E2__current = null;
							_003C_003E1__state = 3;
							goto IL_05da;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
						if ((UnityEngine.Object)0 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
							if ((nint)0 == 0)
							{
								goto IL_0517;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
							((CanvasGroup)0).alpha = 0f;
						}
						_ = 0;
						GameObject gameObject = _003C_003E4__this.gameObject;
						if ((object)gameObject != null)
						{
							gameObject.SetActive(value: false);
							goto IL_0250;
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					float deltaTime2 = Time.deltaTime;
					float num4 = deltaTime2 + _003Ct_003E5__3;
					_003Ct_003E5__3 = num4;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0572;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
					float num5;
					if ((UnityEngine.Object)0 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
						if ((nint)0 == 0)
						{
							goto IL_0517;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
						num5 = ((CanvasGroup)0).alpha;
					}
					else
					{
						num5 = 0f;
					}
					_003Cstart_003E5__2 = num5;
					_003Ct_003E5__3 = 0f;
					goto IL_0572;
				}
			}
			goto IL_0517;
			IL_0517:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0250:
			return false;
			IL_0572:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+30]");
			if (0f > _003Ct_003E5__3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
				if ((UnityEngine.Object)0 != null)
				{
					float num6 = _003Ct_003E5__3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+30]");
					float num7 = num6 / 0f;
					if (!(0f > num7))
					{
						if (num7 > 1f)
						{
							num7 = 1f;
						}
					}
					else
					{
						num7 = 0f;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
					if ((nint)0 == 0)
					{
						goto IL_0517;
					}
					float num8 = 1f - _003Cstart_003E5__2;
					float num9 = num8 * num7;
					float alpha2 = num9 + _003Cstart_003E5__2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
					((CanvasGroup)0).alpha = alpha2;
				}
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
				if ((UnityEngine.Object)0 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
					if ((nint)0 == 0)
					{
						goto IL_0517;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+20]");
					((CanvasGroup)0).alpha = 1f;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rbx_v1 (UnityEngine.Component)+34]");
				WaitForSeconds waitForSeconds = new WaitForSeconds(0f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 2;
			}
			goto IL_05da;
			IL_05da:
			return true;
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
	private sealed class _003CWaitThenShow_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public TipToast _003C_003E4__this;

		public Func<bool> ready;

		public string message;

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
		public _003CWaitThenShow_003Ed__14(int _003C_003E1__state)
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
			//IL_0107: Expected I4, but got I8
			//IL_01b7: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_005c: Expected I4, but got I8
			TipToast tipToast = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag && (nint)obj != 1)
				{
					goto IL_00f2;
				}
				Func<bool> func = ready;
				_003C_003E1__state = -1;
				if (ready != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v74 @ rcx_v11 (System.Func`1<System.Boolean>)+18] (should have been resolved before IL gen)");
					object obj2 = default;
					if (obj2 == null)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 2;
						return true;
					}
					if ((object)_003C_003E4__this != null)
					{
						_003C_003E4__this.ShowText(message);
						goto IL_00f2;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (tipToast.group != null)
					{
						if ((object)tipToast.group == null)
						{
							goto IL_01a9;
						}
						tipToast.group.alpha = 0f;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			goto IL_01a9;
			IL_00f2:
			return false;
			IL_01a9:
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
	private CanvasGroup group;

	[SerializeField]
	private Text messageText;

	[SerializeField]
	private float fadeInDuration = 0.3f;

	[SerializeField]
	private float showDuration = 3f;

	[SerializeField]
	private float fadeOutDuration = 0.5f;

	private static TipToast instance;

	private Coroutine routine;

	public static TipToast Instance
	{
		get
		{
			if (instance == null)
			{
				TipToast tipToast = UnityEngine.Object.FindFirstObjectByType<TipToast>(FindObjectsInactive.Include);
				instance = tipToast;
			}
			return instance;
		}
	}

	public static bool IsShowing
	{
		get
		{
			//IL_00ac: Expected I4, but got Obj
			bool flag = instance != null;
			if (!flag)
			{
				return flag;
			}
			TipToast tipToast = instance;
			if ((object)instance != null)
			{
				bool flag2 = (nint)tipToast.routine < 0;
				bool flag3 = tipToast.routine == null;
				bool flag4 = !flag2;
				bool flag5 = !flag3;
				return flag5 & flag4;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public void Show(string key)
	{
		string text = LanguageManager.GetText(key);
		ShowText(text);
	}

	public void ShowText(string message)
	{
		instance = this;
		GameObject gameObject = base.gameObject;
		gameObject.SetActive(value: true);
		if (messageText != null)
		{
			messageText.text = message;
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				messageText.font = currentFont;
			}
		}
		if (routine != null)
		{
			StopCoroutine(routine);
		}
		_003CShowRoutine_003Ed__15 obj = new _003CShowRoutine_003Ed__15(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj);
		routine = coroutine;
	}

	public void ShowTextWhen(string message, Func<bool> ready)
	{
		instance = this;
		GameObject gameObject = base.gameObject;
		gameObject.SetActive(value: true);
		if (routine != null)
		{
			StopCoroutine(routine);
		}
		_003CWaitThenShow_003Ed__14 obj = new _003CWaitThenShow_003Ed__14(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.message = message;
		obj.ready = ready;
		Coroutine coroutine = StartCoroutine(obj);
		routine = coroutine;
	}

	[IteratorStateMachine(typeof(_003CWaitThenShow_003Ed__14))]
	private IEnumerator WaitThenShow(string message, Func<bool> ready)
	{
		_003CWaitThenShow_003Ed__14 obj = new _003CWaitThenShow_003Ed__14(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.message = message;
		obj.ready = ready;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShowRoutine_003Ed__15))]
	private IEnumerator ShowRoutine()
	{
		_003CShowRoutine_003Ed__15 obj = new _003CShowRoutine_003Ed__15(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}
}
