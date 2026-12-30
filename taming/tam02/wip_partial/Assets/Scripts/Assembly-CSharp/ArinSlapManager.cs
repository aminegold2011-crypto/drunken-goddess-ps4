using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class ArinSlapManager : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CArinSlap_003Ed__18 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinSlapManager _003C_003E4__this;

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
		public _003CArinSlap_003Ed__18(int _003C_003E1__state)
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
			//IL_00e0: Expected I4, but got I8
			//IL_00f3: Expected I4, but got Obj
			ArinSlapManager arinSlapManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null && (object)arinSlapManager.arinSlap != null)
				{
					arinSlapManager.arinSlap.SetActive(value: true);
					_003C_003E2__current = new _003CShowSlapEffect_003Ed__19(0)
					{
						_003C_003E1__state = 0,
						_003C_003E4__this = _003C_003E4__this
					};
					_003C_003E1__state = 1;
					return true;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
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

	[CompilerGenerated]
	private sealed class _003CFadeCanvasGroupAlpha_003Ed__22 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public CanvasGroup cg;

		public float startAlpha;

		public float targetAlpha;

		public float duration;

		private float _003CcurrentTime_003E5__2;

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
		public _003CFadeCanvasGroupAlpha_003Ed__22(int _003C_003E1__state)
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
			//IL_002e: Expected F4, but got I4
			//IL_0064: Expected I4, but got I8
			//IL_01be: Expected I4, but got Obj
			//IL_0111: Expected F4, but got I4
			if (_003C_003E1__state == 0)
			{
				_003CcurrentTime_003E5__2 = _003C_003E1__state;
			}
			else if (_003C_003E1__state != 1)
			{
				goto IL_01aa;
			}
			_003C_003E1__state = -1;
			if (duration > _003CcurrentTime_003E5__2)
			{
				float deltaTime = Time.deltaTime;
				float num = (_003CcurrentTime_003E5__2 = deltaTime + _003CcurrentTime_003E5__2) / duration;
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
				if ((object)cg != null)
				{
					float num2 = targetAlpha - startAlpha;
					float num3 = num2 * num;
					float alpha = num3 + startAlpha;
					cg.alpha = alpha;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)cg != null)
			{
				cg.alpha = targetAlpha;
				goto IL_01aa;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_01aa:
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
	private sealed class _003CShakeBgDiagonal_003Ed__21 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Image bgImage;

		private Vector3 _003CoriginalPos_003E5__2;

		private float _003Cspeed_003E5__3;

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
		public _003CShakeBgDiagonal_003Ed__21(int _003C_003E1__state)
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
			//IL_0031: Expected I4, but got I8
			//IL_00e3: Expected I4, but got I8
			//IL_0177: Expected I4, but got Obj
			//IL_0098: Expected VT, but got F4
			//IL_0146: Expected VT, but got Ref
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)bgImage != null)
				{
					Transform transform = bgImage.transform;
					if ((object)transform != null)
					{
						Vector3 localPosition = transform.localPosition;
						_003CoriginalPos_003E5__2 = (Vector3)localPosition.x;
						_ = localPosition.z;
						_003Cspeed_003E5__3 = 20f;
						goto IL_0177;
					}
				}
				goto IL_0169;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				goto IL_0177;
			}
			return false;
			IL_0177:
			float time = Time.time;
			float num = time * _003Cspeed_003E5__3;
			float num2 = num / 10f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
			float num3 = num2 * 10f;
			float num4 = num - num3;
			if (0f > num4 || num4 > 10f)
			{
			}
			if ((object)bgImage != null)
			{
				Transform transform2 = bgImage.transform;
				if ((object)transform2 != null)
				{
					object obj = default;
					transform2.localPosition = (Vector3)(&obj);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			goto IL_0169;
			IL_0169:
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
	private sealed class _003CShakeBgVertical_003Ed__20 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Image bgImage;

		private Vector3 _003CoriginalPos_003E5__2;

		private float _003Cspeed_003E5__3;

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
		public _003CShakeBgVertical_003Ed__20(int _003C_003E1__state)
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
			//IL_0031: Expected I4, but got I8
			//IL_00e3: Expected I4, but got I8
			//IL_0177: Expected I4, but got Obj
			//IL_0098: Expected VT, but got F4
			//IL_0146: Expected VT, but got Ref
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)bgImage != null)
				{
					Transform transform = bgImage.transform;
					if ((object)transform != null)
					{
						Vector3 localPosition = transform.localPosition;
						_003CoriginalPos_003E5__2 = (Vector3)localPosition.x;
						_ = localPosition.z;
						_003Cspeed_003E5__3 = 20f;
						goto IL_0177;
					}
				}
				goto IL_0169;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				goto IL_0177;
			}
			return false;
			IL_0177:
			float time = Time.time;
			float num = time * _003Cspeed_003E5__3;
			float num2 = num / 20f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
			float num3 = num2 * 20f;
			float num4 = num - num3;
			if (0f > num4 || num4 > 20f)
			{
			}
			if ((object)bgImage != null)
			{
				Transform transform2 = bgImage.transform;
				if ((object)transform2 != null)
				{
					object obj = default;
					transform2.localPosition = (Vector3)(&obj);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			goto IL_0169;
			IL_0169:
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
	private sealed class _003CShowSlapEffect_003Ed__19 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinSlapManager _003C_003E4__this;

		private CanvasGroup _003Ccut1CG_003E5__2;

		private CanvasGroup _003Ccut2CG_003E5__3;

		private Vector3 _003CoriginalPos_003E5__4;

		private float _003CshakeTime_003E5__5;

		private float _003CshakeAmount_003E5__6;

		private float _003Celapsed_003E5__7;

		private Coroutine _003Ccut1BgShake_003E5__8;

		private Coroutine _003Ccut2BgShake_003E5__9;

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
		public _003CShowSlapEffect_003Ed__19(int _003C_003E1__state)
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
			while (true)
			{
				int num = _003C_003E1__state;
				if (_003C_003E1__state > 5)
				{
					break;
				}
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ rdx_v1+565108+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v60 @ rcx_v3 (should have been resolved before IL gen)");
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
	private GameObject arinSlap;

	[SerializeField]
	private GameObject cut1;

	[SerializeField]
	private GameObject cut2;

	[SerializeField]
	private Image cut1_bg;

	[SerializeField]
	private Image cut1_text;

	[SerializeField]
	private Image cut1_line;

	[SerializeField]
	private Image cut2_bg;

	[SerializeField]
	private Image cut2_body;

	[SerializeField]
	private Image cut2_face;

	[SerializeField]
	private Image cut2_nipple;

	[SerializeField]
	private Image cut2_top;

	[SerializeField]
	private Image cut2_bottom;

	[SerializeField]
	private Image cut2_line;

	[SerializeField]
	private Sprite[] cut1_textSprites;

	[SerializeField]
	private Sprite[] cut2_nippleSprites;

	[SerializeField]
	private UIManager uiManager;

	[SerializeField]
	private SoundManager soundManager;

	public void SetNippleSprite(int nippleSize)
	{
		//IL_001d: Expected Obj, but got I4
		Sprite[] array = cut2_nippleSprites;
		object obj = nippleSize - 1;
		cut2_nipple.sprite = array[obj];
	}

	[IteratorStateMachine(typeof(_003CArinSlap_003Ed__18))]
	public IEnumerator ArinSlap()
	{
		_003CArinSlap_003Ed__18 obj = new _003CArinSlap_003Ed__18(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShowSlapEffect_003Ed__19))]
	private IEnumerator ShowSlapEffect()
	{
		_003CShowSlapEffect_003Ed__19 obj = new _003CShowSlapEffect_003Ed__19(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShakeBgVertical_003Ed__20))]
	private IEnumerator ShakeBgVertical(Image bgImage)
	{
		_003CShakeBgVertical_003Ed__20 obj = new _003CShakeBgVertical_003Ed__20(0);
		obj._003C_003E1__state = 0;
		obj.bgImage = bgImage;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShakeBgDiagonal_003Ed__21))]
	private IEnumerator ShakeBgDiagonal(Image bgImage)
	{
		_003CShakeBgDiagonal_003Ed__21 obj = new _003CShakeBgDiagonal_003Ed__21(0);
		obj._003C_003E1__state = 0;
		obj.bgImage = bgImage;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CFadeCanvasGroupAlpha_003Ed__22))]
	private IEnumerator FadeCanvasGroupAlpha(CanvasGroup cg, float startAlpha, float targetAlpha, float duration)
	{
		_003CFadeCanvasGroupAlpha_003Ed__22 obj = new _003CFadeCanvasGroupAlpha_003Ed__22(0);
		obj._003C_003E1__state = 0;
		obj.cg = cg;
		obj.startAlpha = startAlpha;
		obj.targetAlpha = targetAlpha;
		float duration2 = default;
		obj.duration = duration2;
		return obj;
	}
}
