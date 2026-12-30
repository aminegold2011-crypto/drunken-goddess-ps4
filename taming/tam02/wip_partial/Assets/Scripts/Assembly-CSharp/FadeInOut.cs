using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

public class FadeInOut : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CFadeIn_003Ed__15 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public FadeInOut _003C_003E4__this;

		private float _003CelapsedTime_003E5__2;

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
		public _003CFadeIn_003Ed__15(int _003C_003E1__state)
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
			//IL_0047: Expected F4, but got I4
			//IL_01dc: Expected I4, but got I8
			//IL_03a6: Expected I4, but got Obj
			//IL_032e: Expected VT, but got Ref
			//IL_02ae: Expected VT, but got Ref
			//IL_019e: Expected VT, but got Ref
			FadeInOut fadeInOut = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003CelapsedTime_003E5__2 = _003C_003E1__state;
				if ((object)_003C_003E4__this != null && (object)fadeInOut.blackImage != null)
				{
					GameObject gameObject = fadeInOut.blackImage.gameObject;
					if ((object)gameObject != null)
					{
						if (gameObject.activeInHierarchy)
						{
							goto IL_0136;
						}
						if ((object)fadeInOut.blackImage != null)
						{
							GameObject gameObject2 = fadeInOut.blackImage.gameObject;
							if ((object)gameObject2 != null)
							{
								gameObject2.SetActive(value: true);
								goto IL_0136;
							}
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0392;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_01fb;
				}
			}
			goto IL_0398;
			IL_0398:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0392:
			return false;
			IL_01fb:
			object obj = default;
			if ((float)fadeInOut.fadeDuration > _003CelapsedTime_003E5__2)
			{
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003CelapsedTime_003E5__2;
				_003CelapsedTime_003E5__2 = num;
				if ((object)fadeInOut.blackImage != null)
				{
					Color color = fadeInOut.blackImage.color;
					if ((object)fadeInOut.blackImage != null)
					{
						fadeInOut.blackImage.color = (Color)(&obj);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)fadeInOut.blackImage != null)
			{
				Color color2 = fadeInOut.blackImage.color;
				if ((object)fadeInOut.blackImage != null)
				{
					fadeInOut.blackImage.color = (Color)(&obj);
					if ((object)fadeInOut.blackImage != null)
					{
						GameObject gameObject3 = fadeInOut.blackImage.gameObject;
						if ((object)gameObject3 != null)
						{
							gameObject3.SetActive(value: false);
							goto IL_0392;
						}
					}
				}
			}
			goto IL_0398;
			IL_0136:
			if ((object)fadeInOut.blackImage != null)
			{
				Color color3 = fadeInOut.blackImage.color;
				if ((object)fadeInOut.blackImage != null)
				{
					fadeInOut.blackImage.color = (Color)(&obj);
					object obj2 = default;
					obj = obj2;
					goto IL_01fb;
				}
			}
			goto IL_0398;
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
	private sealed class _003CFadeInAndOut_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public FadeInOut _003C_003E4__this;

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
		public _003CFadeInAndOut_003Ed__14(int _003C_003E1__state)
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
			//IL_018b: Expected I4, but got I8
			//IL_01fa: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_012a: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_0157: Expected F4, but got I4
			//IL_00ba: Expected I4, but got I8
			//IL_006e: Expected I4, but got I8
			FadeInOut fadeInOut = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 == 1)
						{
							_003C_003E1__state = -1;
							if ((object)_003C_003E4__this == null)
							{
								goto IL_01ec;
							}
							SceneManager.LoadScene(fadeInOut.nextSceneName);
						}
						return false;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						IEnumerator routine = _003C_003E4__this.FadeOut();
						Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
						_003C_003E2__current = coroutine;
						_003C_003E1__state = 3;
						return true;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(fadeInOut.delayBetweenFades);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						return true;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					IEnumerator routine2 = _003C_003E4__this.FadeIn();
					Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(routine2);
					_003C_003E2__current = coroutine2;
					_003C_003E1__state = 1;
					return true;
				}
			}
			goto IL_01ec;
			IL_01ec:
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
	private sealed class _003CFadeOut_003Ed__16 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public FadeInOut _003C_003E4__this;

		private float _003CelapsedTime_003E5__2;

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
		public _003CFadeOut_003Ed__16(int _003C_003E1__state)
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
			//IL_0047: Expected F4, but got I4
			//IL_01dc: Expected I4, but got I8
			//IL_0341: Expected I4, but got Obj
			//IL_032e: Expected VT, but got Ref
			//IL_02ae: Expected VT, but got Ref
			//IL_019e: Expected VT, but got Ref
			FadeInOut fadeInOut = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003CelapsedTime_003E5__2 = _003C_003E1__state;
				if ((object)_003C_003E4__this != null && (object)fadeInOut.blackImage != null)
				{
					GameObject gameObject = fadeInOut.blackImage.gameObject;
					if ((object)gameObject != null)
					{
						if (gameObject.activeInHierarchy)
						{
							goto IL_0136;
						}
						if ((object)fadeInOut.blackImage != null)
						{
							GameObject gameObject2 = fadeInOut.blackImage.gameObject;
							if ((object)gameObject2 != null)
							{
								gameObject2.SetActive(value: true);
								goto IL_0136;
							}
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0341;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_01fb;
				}
			}
			goto IL_0333;
			IL_0341:
			return false;
			IL_0333:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_01fb:
			object obj = default;
			if ((float)fadeInOut.fadeDuration > _003CelapsedTime_003E5__2)
			{
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003CelapsedTime_003E5__2;
				_003CelapsedTime_003E5__2 = num;
				if ((object)fadeInOut.blackImage != null)
				{
					Color color = fadeInOut.blackImage.color;
					if ((object)fadeInOut.blackImage != null)
					{
						fadeInOut.blackImage.color = (Color)(&obj);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)fadeInOut.blackImage != null)
			{
				Color color2 = fadeInOut.blackImage.color;
				if ((object)fadeInOut.blackImage != null)
				{
					fadeInOut.blackImage.color = (Color)(&obj);
					goto IL_0341;
				}
			}
			goto IL_0333;
			IL_0136:
			if ((object)fadeInOut.blackImage != null)
			{
				Color color3 = fadeInOut.blackImage.color;
				if ((object)fadeInOut.blackImage != null)
				{
					fadeInOut.blackImage.color = (Color)(&obj);
					object obj2 = default;
					obj = obj2;
					goto IL_01fb;
				}
			}
			goto IL_0333;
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
	private sealed class _003CFadeOutAndLoad_003Ed__26 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public FadeInOut _003C_003E4__this;

		public string sceneName;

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
		public _003CFadeOutAndLoad_003Ed__26(int _003C_003E1__state)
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
			//IL_009c: Expected I4, but got I8
			//IL_00c5: Expected I4, but got Obj
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				_003CFadeOut_003Ed__16 routine = new _003CFadeOut_003Ed__16(0)
				{
					_003C_003E1__state = 0,
					_003C_003E4__this = _003C_003E4__this
				};
				Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
				_003C_003E2__current = coroutine;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				SceneManager.LoadScene(sceneName);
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
	private sealed class _003CFadeThroughRoutine_003Ed__25 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public FadeInOut _003C_003E4__this;

		public Action onBlack;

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
		public _003CFadeThroughRoutine_003Ed__25(int _003C_003E1__state)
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
			//IL_011b: Expected I4, but got I8
			//IL_018a: Expected I4, but got Obj
			//IL_002f: Expected Obj, but got I4
			//IL_0094: Expected I4, but got I8
			//IL_0075: Expected I4, but got I8
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				bool result;
				if (!flag)
				{
					bool flag2 = (nint)obj != 1;
					result = false;
					if (!flag2)
					{
						_003C_003E1__state = -1;
						return false;
					}
				}
				else
				{
					Action action = onBlack;
					_003C_003E1__state = -1;
					if (onBlack != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v41.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
					if ((object)_003C_003E4__this == null)
					{
						goto IL_017c;
					}
					IEnumerator routine = _003C_003E4__this.FadeIn();
					Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
					_003C_003E2__current = coroutine;
					_003C_003E1__state = 2;
					result = true;
				}
				return result;
			}
			_003C_003E1__state = -1;
			if ((object)_003C_003E4__this != null)
			{
				IEnumerator routine2 = _003C_003E4__this.FadeOut();
				Coroutine coroutine2 = _003C_003E4__this.StartCoroutine(routine2);
				_003C_003E2__current = coroutine2;
				_003C_003E1__state = 1;
				return true;
			}
			goto IL_017c;
			IL_017c:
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
	private Image blackImage;

	[SerializeField]
	private int fadeDuration;

	[SerializeField]
	private int delayBetweenFades;

	[SerializeField]
	private string nextSceneName;

	[SerializeField]
	private bool fadeInX;

	[SerializeField]
	private bool fadeInAndOut;

	public static string NextScene = "";

	public static LoadingType NextLoadingType = LoadingType.Massage;

	private bool isLoading;

	public static FadeInOut Instance { get; private set; }

	public float BlackAlpha
	{
		get
		{
			//IL_0082: Expected F4, but got I4
			if (blackImage != null)
			{
				GameObject gameObject = blackImage.gameObject;
				if (gameObject.activeInHierarchy)
				{
					Color color = blackImage.color;
					float result = default;
					return result;
				}
			}
			return 0f;
		}
	}

	public bool IsLoading => isLoading;

	private void Awake()
	{
		if (!(Instance != null))
		{
			Instance = this;
			return;
		}
		_003CFadeIn_003Ed__15 obj = new _003CFadeIn_003Ed__15(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj);
	}

	private unsafe void Start()
	{
		//IL_0086: Expected VT, but got Ref
		if (!(blackImage != null))
		{
			Debug.LogError("Black Image is not assigned in the inspector!");
			return;
		}
		GameObject gameObject = blackImage.gameObject;
		gameObject.SetActive(value: true);
		Color color = blackImage.color;
		Image image = blackImage;
		object obj = default;
		image.color = (Color)(&obj);
		if (!fadeInX)
		{
			if (!fadeInAndOut)
			{
				IEnumerator routine = FadeIn();
				Coroutine coroutine = StartCoroutine(routine);
				return;
			}
			_003CFadeInAndOut_003Ed__14 obj2 = new _003CFadeInAndOut_003Ed__14(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			Coroutine coroutine2 = StartCoroutine(obj2);
		}
	}

	[IteratorStateMachine(typeof(_003CFadeInAndOut_003Ed__14))]
	private IEnumerator FadeInAndOut()
	{
		_003CFadeInAndOut_003Ed__14 obj = new _003CFadeInAndOut_003Ed__14(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CFadeIn_003Ed__15))]
	public IEnumerator FadeIn()
	{
		_003CFadeIn_003Ed__15 obj = new _003CFadeIn_003Ed__15(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CFadeOut_003Ed__16))]
	private IEnumerator FadeOut()
	{
		_003CFadeOut_003Ed__16 obj = new _003CFadeOut_003Ed__16(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public void FadeOutAndLoadScene(string sceneName)
	{
		if (!isLoading)
		{
			isLoading = true;
			StopAllCoroutines();
			IEnumerator routine = FadeOutAndLoad(sceneName);
			Coroutine coroutine = StartCoroutine(routine);
		}
	}

	public void FadeOutAndLoadSceneViaLoading(string sceneName, LoadingType loadingType)
	{
		if (!isLoading)
		{
			isLoading = true;
			NextScene = sceneName;
			NextLoadingType = loadingType;
			StopAllCoroutines();
			IEnumerator routine = FadeOutAndLoad("Scenes/Loading");
			Coroutine coroutine = StartCoroutine(routine);
		}
	}

	public void FadeThrough(Action onBlack)
	{
		if (!isLoading)
		{
			StopAllCoroutines();
			_003CFadeThroughRoutine_003Ed__25 obj = new _003CFadeThroughRoutine_003Ed__25(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.onBlack = onBlack;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CFadeThroughRoutine_003Ed__25))]
	private IEnumerator FadeThroughRoutine(Action onBlack)
	{
		_003CFadeThroughRoutine_003Ed__25 obj = new _003CFadeThroughRoutine_003Ed__25(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.onBlack = onBlack;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CFadeOutAndLoad_003Ed__26))]
	private IEnumerator FadeOutAndLoad(string sceneName)
	{
		_003CFadeOutAndLoad_003Ed__26 obj = new _003CFadeOutAndLoad_003Ed__26(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.sceneName = sceneName;
		return obj;
	}

	public FadeInOut()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6799]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		fadeDuration = 1;
		delayBetweenFades = 2;
		nextSceneName = "";
	}
}
