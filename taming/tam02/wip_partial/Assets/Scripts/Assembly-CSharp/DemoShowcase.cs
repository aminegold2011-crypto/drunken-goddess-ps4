using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

public class DemoShowcase : MonoBehaviour
{
	[Serializable]
	public class Slide
	{
		[Tooltip("Capture per language: 0 Japanese, 1 English, 2 Korean, 3 Chinese Traditional, 4 Chinese Simplified. Empty slots use Korean, then English")]
		public Sprite[] images;

		[Tooltip("More captures (e.g. pose 2, pose 3) shown in turn after the first one, crossfading. Same language order")]
		public List<Shot> morePoses;

		public string titleKey;

		public string captionKey;

		public Sprite GetImage()
		{
			return PickLanguage(images);
		}

		public unsafe List<Sprite> GetImages()
		{
			//IL_00a0: Expected Obj, but got I
			List<Sprite> list = new List<Sprite>();
			Sprite sprite = PickLanguage(images);
			if (sprite != null)
			{
				list.Add(sprite);
			}
			if (morePoses != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				object obj = default;
				while (enumerator.MoveNext())
				{
					Sprite sprite3;
					if (obj != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v221 @ stack_-30+10]");
						Sprite sprite2 = PickLanguage((Sprite[])0);
						sprite3 = sprite2;
					}
					else
					{
						sprite3 = null;
					}
					if (sprite3 != null)
					{
						if (list == null)
						{
							throw new NullReferenceException();
						}
						list.Add(sprite3);
					}
				}
				((List<Shot>.Enumerator*)(&enumerator))->Dispose();
			}
			return list;
		}

		public Slide()
		{
			Sprite[] array = new Sprite[5];
			images = array;
			List<Shot> list = new List<Shot>();
			morePoses = list;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}
	}

	[Serializable]
	public class Shot
	{
		public Sprite[] images;

		public Shot()
		{
			Sprite[] array = new Sprite[5];
			images = array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}
	}

	[Serializable]
	public class Link
	{
		public string label;

		public string url;
	}

	private class ButtonFx : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler
	{
		private float hoverScale;

		private Graphic fill;

		private Color fillNormal;

		private Color fillHover;

		private Text label;

		private Color textNormal;

		private Color textHover;

		private bool hovering;

		private bool pressing;

		private float k;

		public void Setup(float scale, Graphic fillGraphic, Color normal, Color hover, Text text, Color textColorNormal, Color textColorHover)
		{
			//IL_0023: Expected VT, but got F4
			//IL_0037: Expected VT, but got Obj
			//IL_0046: Expected VT, but got Obj
			//IL_0050: Expected VT, but got Obj
			hoverScale = scale;
			fill = fillGraphic;
			fillNormal = (Color)normal.r;
			Text text2 = default;
			label = text2;
			object obj = default;
			fillHover = (Color)obj;
			object obj2 = default;
			textNormal = (Color)obj2;
			object obj3 = default;
			textHover = (Color)obj3;
		}

		public void OnPointerEnter(PointerEventData eventData)
		{
			hovering = true;
		}

		public void OnPointerExit(PointerEventData eventData)
		{
			hovering = false;
		}

		public void OnPointerDown(PointerEventData eventData)
		{
			pressing = true;
		}

		public void OnPointerUp(PointerEventData eventData)
		{
			pressing = false;
		}

		private unsafe void Update()
		{
			//IL_0035: Expected F4, but got I4
			//IL_0267: Unknown result type (might be due to invalid IL or missing references)
			//IL_026c: Expected Obj, but got Unknown
			//IL_0274: Invalid comparison between F4 and Obj
			//IL_00f6: Expected VT, but got Ref
			//IL_0181: Expected VT, but got Ref
			//IL_0209: Expected VT, but got Ref
			float num = ((!hovering) ? 0f : 1f);
			float unscaledDeltaTime = Time.unscaledDeltaTime;
			float num2 = unscaledDeltaTime * 7f;
			float num3 = num - k;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj = num3 & 0;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
			{
				float num4 = num - k;
				float num5 = ((num4 < 0f) ? (-1f) : 1f);
				float num6 = num5 * num2;
				num = num6 + k;
			}
			float num7 = num + num;
			k = num;
			float num8 = num * num;
			float num9 = 3f - num7;
			float num10 = num8 * num9;
			if (0f > num10 || !(num10 > 1f))
			{
			}
			if (pressing)
			{
			}
			Transform transform = base.transform;
			Transform transform2 = base.transform;
			Vector3 localScale = transform2.localScale;
			float unscaledDeltaTime2 = Time.unscaledDeltaTime;
			float num11 = unscaledDeltaTime2 * 18f;
			if (0f > num11 || num11 > 1f)
			{
			}
			float num12 = default;
			transform.localScale = (Vector3)(&num12);
			bool flag = fill != null;
			bool flag2 = !flag;
			Vector3 vector = Vector3.one;
			if (!flag2)
			{
				if (0f > num10 || !(num10 > 1f))
				{
				}
				fill.color = (Color)(&vector);
				Vector3 vector2 = default;
				vector = vector2;
			}
			if (label != null)
			{
				if (0f > num10 || num10 > 1f)
				{
				}
				label.color = (Color)(&vector);
			}
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass64_0
	{
		public string url;

		internal void _003CShowCard_003Eb__0()
		{
			Application.OpenURL(url);
		}
	}

	[CompilerGenerated]
	private sealed class _003CFade_003Ed__57 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float seconds;

		public DemoShowcase _003C_003E4__this;

		public CanvasGroup group;

		public float to;

		private float _003Cfrom_003E5__2;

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
		public _003CFade_003Ed__57(int _003C_003E1__state)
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
			//IL_0031: Expected I4, but got I8
			//IL_00eb: Expected I4, but got I8
			//IL_0229: Expected I4, but got Obj
			//IL_017c: Expected F4, but got I4
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (0f > seconds)
				{
					DemoShowcase demoShowcase = _003C_003E4__this;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_021b;
					}
					seconds = demoShowcase.fadeSeconds;
				}
				if ((object)group == null)
				{
					goto IL_021b;
				}
				float alpha = group.alpha;
				_003Cfrom_003E5__2 = alpha;
				_003Ct_003E5__3 = 0f;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0215;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num = unscaledDeltaTime + _003Ct_003E5__3;
				_003Ct_003E5__3 = num;
			}
			if (seconds > _003Ct_003E5__3)
			{
				float num2 = _003Ct_003E5__3 / seconds;
				if (!(0f > num2))
				{
					if (num2 > 1f)
					{
						num2 = 1f;
					}
				}
				else
				{
					num2 = 0f;
				}
				if ((object)group != null)
				{
					float num3 = to - _003Cfrom_003E5__2;
					float num4 = num3 * num2;
					float alpha2 = num4 + _003Cfrom_003E5__2;
					group.alpha = alpha2;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)group != null)
			{
				group.alpha = to;
				goto IL_0215;
			}
			goto IL_021b;
			IL_0215:
			return false;
			IL_021b:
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
	private sealed class _003CHoldOrClick_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public float seconds;

		private float _003Ct_003E5__2;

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
		public _003CHoldOrClick_003Ed__54(int _003C_003E1__state)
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
			//IL_0135: Expected I4, but got I8
			//IL_002f: Expected Obj, but got I4
			//IL_00a4: Expected I4, but got I8
			//IL_006c: Expected I4, but got I8
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_0120;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__2;
					_003Ct_003E5__2 = num;
				}
				else
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = 0f;
				}
				if (seconds > _003Ct_003E5__2 && !Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space) && !Input.GetKeyDown(KeyCode.Return))
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				}
				goto IL_0120;
			}
			_003C_003E1__state = -1;
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
			IL_0120:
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
	private sealed class _003CPlayRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public DemoShowcase _003C_003E4__this;

		public bool isS;

		public bool showChapter;

		private List<(List<Slide> route, Color accent)> _003Cpages_003E5__2;

		private List<(List<Slide> route, Color accent)>.Enumerator _003C_003E7__wrap2;

		private List<Sprite> _003Cshots_003E5__4;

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
		public _003CPlayRoutine_003Ed__53(int _003C_003E1__state)
		{
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		unsafe void IDisposable.Dispose()
		{
			//IL_0065: Unknown result type (might be due to invalid IL or missing references)
			//IL_006a: Expected VT, but got Unknown
			//IL_0073: Expected Ref, but got VT
			//IL_002f: Expected Obj, but got I4
			if (_003C_003E1__state != -3)
			{
				object obj = _003C_003E1__state + -7;
				if ((nint)obj > 2)
				{
					return;
				}
			}
			_ = 4294967295L;
			object obj2 = default;
			List<(List<Slide>, Color)>.Enumerator enumerator = (List<(List<Slide>, Color)>.Enumerator)(obj2 + 56);
			((List<(List<Slide>, Color)>.Enumerator*)enumerator)->Dispose();
		}

		private bool MoveNext()
		{
			//IL_004b: Expected Obj, but got I
			//IL_0012: Expected Obj, but got I8
			//IL_002c: Expected Obj, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ stack_8_v2+10]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ stack_8_v2+10]");
			if ((nint)0 <= (nint)11)
			{
				object obj2 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v68 @ r8_v1+41C600+v50 @ rax_v4*4]");
				object obj3 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v70 @ rcx_v3 (should have been resolved before IL gen)");
			}
			return false;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		private unsafe void _003C_003Em__Finally1()
		{
			//IL_0014: Expected I4, but got I8
			//IL_001a: Unknown result type (might be due to invalid IL or missing references)
			//IL_001f: Expected VT, but got Unknown
			//IL_0028: Expected Ref, but got VT
			_003C_003E1__state = -1;
			List<(List<Slide>, Color)>.Enumerator enumerator = (List<(List<Slide>, Color)>.Enumerator)(this + 56);
			((List<(List<Slide>, Color)>.Enumerator*)enumerator)->Dispose();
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
	private sealed class _003CScaleLine_003Ed__56 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RectTransform line;

		public float from;

		public float to;

		public float seconds;

		private float _003Ct_003E5__2;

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
		public _003CScaleLine_003Ed__56(int _003C_003E1__state)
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
			//IL_003d: Expected F4, but got I4
			//IL_0073: Expected I4, but got I8
			//IL_01a1: Expected I4, but got Obj
			//IL_0188: Expected VT, but got Ref
			//IL_0104: Expected F4, but got I4
			//IL_013d: Expected VT, but got Ref
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 = _003C_003E1__state;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_018d;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num = unscaledDeltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
			}
			object obj = default;
			if (seconds > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / seconds;
				if (!(0f > num2))
				{
					if (num2 > 1f)
					{
						num2 = 1f;
					}
				}
				else
				{
					num2 = 0f;
				}
				float num3 = num2 * -2f;
				float num4 = num2 * 3f;
				float num5 = num3 * num2;
				float num6 = num4 * num2;
				float num7 = num5 * num2;
				float num8 = num7 + num6;
				float num9 = 1f - num8;
				float num10 = num9 * 0f;
				float num11 = num10 + num8;
				if (0f > num11 || num11 > 1f)
				{
				}
				if ((object)line != null)
				{
					line.localScale = (Vector3)(&obj);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)line != null)
			{
				line.localScale = (Vector3)(&obj);
				goto IL_018d;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_018d:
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
	private sealed class _003CShowChapter_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public DemoShowcase _003C_003E4__this;

		private RectTransform _003Cline_003E5__2;

		private Coroutine _003Cdraw_003E5__3;

		private Coroutine _003Cshrink_003E5__4;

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
		public _003CShowChapter_003Ed__55(int _003C_003E1__state)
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
				if (_003C_003E1__state <= 8)
				{
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v52 @ rdx_v1+41D08C+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)");
					continue;
				}
				break;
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
	private sealed class _003CShowShots_003Ed__58 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public DemoShowcase _003C_003E4__this;

		public List<Sprite> shots;

		private int _003Cindex_003E5__2;

		private int _003Clast_003E5__3;

		private float _003Ctimer_003E5__4;

		private float _003Cshown_003E5__5;

		private float _003Ct_003E5__6;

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
		public _003CShowShots_003Ed__58(int _003C_003E1__state)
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
			//IL_04dd: Expected I4, but got I8
			//IL_061c: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_006e: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_013b: Expected I4, but got I8
			//IL_05ac: Expected I4, but got I8
			//IL_05f7: Expected VT, but got Ref
			//IL_0195: Expected VT, but got Ref
			//IL_02a9: Expected I4, but got I8
			//IL_03e0: Expected VT, but got Ref
			DemoShowcase demoShowcase = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			object obj3 = default;
			int num5;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						float unscaledDeltaTime = Time.unscaledDeltaTime;
						float num = unscaledDeltaTime + _003Ct_003E5__6;
						_003Ct_003E5__6 = num;
						if ((object)_003C_003E4__this == null)
						{
							goto IL_060e;
						}
						goto IL_0667;
					}
					if ((nint)obj2 != 1)
					{
						goto IL_01d9;
					}
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime2 = Time.unscaledDeltaTime;
				float num2 = unscaledDeltaTime2 + _003Ctimer_003E5__4;
				_003Ctimer_003E5__4 = num2;
				float unscaledDeltaTime3 = Time.unscaledDeltaTime;
				float num3 = unscaledDeltaTime3 + _003Cshown_003E5__5;
				bool flag2 = num3 < 3f;
				_003Cshown_003E5__5 = num3;
				bool flag3 = !flag2;
				if ((object)_003C_003E4__this != null)
				{
					if (flag3)
					{
						float num4 = num3 * 3f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
					}
					if ((object)demoShowcase.clickHint != null)
					{
						demoShowcase.clickHint.color = (Color)(&obj3);
						if (flag3 && ClickedOutside(demoShowcase.dotRow))
						{
							goto IL_01d9;
						}
						if (demoShowcase.requestedShot < 0)
						{
							if (_003Cindex_003E5__2 < _003Clast_003E5__3)
							{
								bool flag4 = _003Ctimer_003E5__4 < demoShowcase.poseSeconds;
								if (!(_003Ctimer_003E5__4 < demoShowcase.poseSeconds))
								{
									num5 = _003Cindex_003E5__2 + 1;
									if (!flag4)
									{
										goto IL_06a9;
									}
								}
							}
							goto IL_0692;
						}
						num5 = demoShowcase.requestedShot;
						demoShowcase.requestedShot = -1;
						goto IL_06a9;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					string text = UIText.Get("ui.demo.click");
					if ((object)demoShowcase.clickHint != null)
					{
						demoShowcase.clickHint.text = text;
						List<Sprite> list = shots;
						_003Cindex_003E5__2 = 0;
						if (shots != null)
						{
							int num6 = list._size - 1;
							_003Ctimer_003E5__4 = 0f;
							_003Clast_003E5__3 = num6;
							demoShowcase.requestedShot = -1;
							_003C_003E4__this.SetDots(shots, _003Cindex_003E5__2);
							if ((object)demoShowcase.clickHint != null)
							{
								demoShowcase.clickHint.color = (Color)(&obj3);
								_003C_003E2__current = null;
								_003C_003E1__state = 1;
								goto IL_06c7;
							}
						}
					}
				}
			}
			goto IL_060e;
			IL_06a9:
			if (num5 != _003Cindex_003E5__2)
			{
				_003Cindex_003E5__2 = num5;
				_003C_003E4__this.SetDots(shots, num5);
				if (shots != null)
				{
					Sprite sprite = shots[_003Cindex_003E5__2];
					if ((object)demoShowcase.slideImageNext != null)
					{
						demoShowcase.slideImageNext.sprite = sprite;
						if ((object)demoShowcase.slideImageNext != null)
						{
							GameObject gameObject = demoShowcase.slideImageNext.gameObject;
							if ((object)gameObject != null)
							{
								gameObject.SetActive(value: true);
								_003Ct_003E5__6 = 0f;
								object obj4 = default;
								obj3 = obj4;
								goto IL_0667;
							}
						}
					}
				}
				goto IL_060e;
			}
			goto IL_0692;
			IL_060e:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0692:
			_003C_003E2__current = null;
			_003C_003E1__state = 3;
			goto IL_06c7;
			IL_06c7:
			return true;
			IL_01d9:
			return false;
			IL_0667:
			if (demoShowcase.poseFadeSeconds > _003Ct_003E5__6)
			{
				if ((object)demoShowcase.slideImageNext != null)
				{
					demoShowcase.slideImageNext.color = (Color)(&obj3);
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					goto IL_06c7;
				}
			}
			else if (shots != null)
			{
				Sprite sprite2 = shots[_003Cindex_003E5__2];
				if ((object)demoShowcase.slideImage != null)
				{
					demoShowcase.slideImage.sprite = sprite2;
					if ((object)demoShowcase.slideImageNext != null)
					{
						GameObject gameObject2 = demoShowcase.slideImageNext.gameObject;
						if ((object)gameObject2 != null)
						{
							gameObject2.SetActive(value: false);
							_003Ctimer_003E5__4 = 0f;
							goto IL_0692;
						}
					}
				}
			}
			goto IL_060e;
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
	private sealed class _003CWaitClick_003Ed__63 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public DemoShowcase _003C_003E4__this;

		public string hintKey;

		public float lockSeconds;

		public RectTransform except;

		private float _003Cshown_003E5__2;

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
		public _003CWaitClick_003Ed__63(int _003C_003E1__state)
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
			//IL_00cd: Expected I4, but got I8
			//IL_0297: Expected I4, but got Obj
			//IL_0039: Expected Obj, but got I4
			//IL_0095: Expected I4, but got I8
			//IL_0132: Expected I, but got Obj
			//IL_0081: Expected I4, but got I8
			//IL_018f: Expected I, but got Obj
			//IL_01a1: Expected VT, but got Ref
			//IL_01b5: Expected Obj, but got I4
			//IL_0272: Expected VT, but got Ref
			DemoShowcase demoShowcase = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_0064;
					}
					_003C_003E1__state = -1;
					goto IL_029c;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num = unscaledDeltaTime + _003Ct_003E5__3;
				_003Ct_003E5__3 = num;
				goto IL_02b9;
			}
			_003C_003E1__state = -1;
			object obj2 = default;
			if ((object)_003C_003E4__this != null)
			{
				Text clickHint = demoShowcase.clickHint;
				string text = UIText.Get(hintKey);
				if ((object)demoShowcase.clickHint != null)
				{
					nint num2 = (nint)clickHint;
					demoShowcase.clickHint.text = text;
					_003C_003E4__this.SetFont(demoShowcase.clickHint);
					Text clickHint2 = demoShowcase.clickHint;
					if ((object)demoShowcase.clickHint != null)
					{
						nint num3 = (nint)clickHint2;
						demoShowcase.clickHint.color = (Color)(&obj2);
						_003Ct_003E5__3 = 0f;
						obj2 = 0;
						goto IL_02b9;
					}
				}
			}
			goto IL_0289;
			IL_02b9:
			if (lockSeconds > _003Ct_003E5__3)
			{
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				goto IL_02dc;
			}
			_003Cshown_003E5__2 = 0f;
			goto IL_029c;
			IL_0289:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_029c:
			if (ClickedOutside(except))
			{
				goto IL_0064;
			}
			float unscaledDeltaTime2 = Time.unscaledDeltaTime;
			float num4 = (_003Cshown_003E5__2 = unscaledDeltaTime2 + _003Cshown_003E5__2);
			if ((object)_003C_003E4__this != null)
			{
				float num5 = num4 * 3f;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
				if ((object)demoShowcase.clickHint != null)
				{
					demoShowcase.clickHint.color = (Color)(&obj2);
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					goto IL_02dc;
				}
			}
			goto IL_0289;
			IL_0064:
			return false;
			IL_02dc:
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

	[Header("Slides (S route / M route). Each route shows as one page: title and caption of its first slide, then every capture of all its slides in turn")]
	[SerializeField]
	private List<Slide> sSlides;

	[SerializeField]
	private List<Slide> mSlides;

	[Header("Ending")]
	[SerializeField]
	private List<Link> links;

	[SerializeField]
	private string titleSceneName;

	[Tooltip("When a demo save that already chose a route is loaded in the lobby, show this again (the demo can't go further)")]
	[SerializeField]
	private bool showOnLoadAfterChoice;

	[Header("Look")]
	[SerializeField]
	private float fadeSeconds;

	[Tooltip("Seconds each capture stays before crossfading to the next one (a click moves on at once; the last one waits for a click)")]
	[SerializeField]
	private float poseSeconds;

	[SerializeField]
	private float poseFadeSeconds;

	[SerializeField]
	private Color backgroundColor;

	[SerializeField]
	private Color frameColor;

	[SerializeField]
	private Color textColor;

	[SerializeField]
	private Color subTextColor;

	[SerializeField]
	private Color sColor;

	[SerializeField]
	private Color mColor;

	[SerializeField]
	private Color chapterColor;

	[Tooltip("Seconds the chapter screen stays before moving on (a click skips it)")]
	[SerializeField]
	private float chapterHoldSeconds;

	[SerializeField]
	private float chapterFadeSeconds;

	private CanvasGroup rootGroup;

	private CanvasGroup cardGroup;

	private Text cardTitle;

	private Text cardSub;

	private RectTransform linkRow;

	private RectTransform cardContent;

	private CanvasGroup slideGroup;

	private RectTransform zoomRoot;

	private Image slideImage;

	private Image slideImageNext;

	private Image slideAccent;

	private Text slideTitle;

	private Text slideCaption;

	private RectTransform dotRow;

	private Text clickHint;

	private CanvasGroup chapterGroup;

	private Text chapterLabel;

	private Image chapterLine;

	private Text chapterName;

	private Font font;

	private int requestedShot;

	public static DemoShowcase Instance { get; private set; }

	public bool IsPlaying { get; private set; }

	private static Sprite PickLanguage(Sprite[] images)
	{
		//IL_00a8: Expected Obj, but got I4
		//IL_00b2: Expected Obj, but got I4
		//IL_023b: Expected Obj, but got I4
		//IL_00c9: Expected Obj, but got I4
		//IL_014e: Unknown result type (might be due to invalid IL or missing references)
		//IL_0153: Expected Obj, but got Unknown
		//IL_01ca: Unknown result type (might be due to invalid IL or missing references)
		//IL_01cf: Expected Obj, but got Unknown
		if (images != null && images.Length != 0)
		{
			int[] array = new int[3];
			int language = UIText.Language;
			if (array == null)
			{
				return (Sprite)(object)new NullReferenceException();
			}
			array[0] = language;
			array[1] = 2;
			array[2] = 1;
			object obj = 0;
			object obj2 = 0;
			object obj3;
			while (true)
			{
				bool flag = (nint)obj2 >= array.Length;
				obj3 = 0;
				if (flag)
				{
					break;
				}
				object obj4 = array[obj];
				if (array[obj] < 0 || array[obj] >= images.Length || images[obj4] == null)
				{
					obj++;
					obj2 = obj;
					continue;
				}
				return images[obj4];
			}
			while ((nint)obj3 < images.Length)
			{
				if (images[obj3] == null)
				{
					obj3++;
					continue;
				}
				return images[obj3];
			}
		}
		return null;
	}

	private void Awake()
	{
		Instance = this;
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Start()
	{
		//IL_00e9: Expected Obj, but got I4
		PlayerData playerData;
		if (!(DataManager.instance != null))
		{
			playerData = null;
		}
		else
		{
			DataManager instance = DataManager.instance;
			playerData = instance.nowPlayer;
		}
		if (showOnLoadAfterChoice && DataManager.IsDemo && playerData != null && playerData.smChoice != 0 && !IsPlaying)
		{
			object obj = playerData.smChoice - 1;
			bool isS = obj == null;
			_003CPlayRoutine_003Ed__53 obj2 = new _003CPlayRoutine_003Ed__53(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			obj2.isS = isS;
			obj2.showChapter = false;
			Coroutine coroutine = StartCoroutine(obj2);
		}
	}

	public void Play(bool isS, bool showChapter = false)
	{
		if (!IsPlaying)
		{
			_003CPlayRoutine_003Ed__53 obj = new _003CPlayRoutine_003Ed__53(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.isS = isS;
			obj.showChapter = showChapter;
			Coroutine coroutine = StartCoroutine(obj);
		}
	}

	[IteratorStateMachine(typeof(_003CPlayRoutine_003Ed__53))]
	private IEnumerator PlayRoutine(bool isS, bool showChapter)
	{
		_003CPlayRoutine_003Ed__53 obj = new _003CPlayRoutine_003Ed__53(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.isS = isS;
		obj.showChapter = showChapter;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CHoldOrClick_003Ed__54))]
	private static IEnumerator HoldOrClick(float seconds)
	{
		_003CHoldOrClick_003Ed__54 obj = new _003CHoldOrClick_003Ed__54(0);
		obj.seconds = seconds;
		obj._003C_003E1__state = 0;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShowChapter_003Ed__55))]
	private IEnumerator ShowChapter()
	{
		_003CShowChapter_003Ed__55 obj = new _003CShowChapter_003Ed__55(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CScaleLine_003Ed__56))]
	private static IEnumerator ScaleLine(RectTransform line, float from, float to, float seconds)
	{
		_003CScaleLine_003Ed__56 obj = new _003CScaleLine_003Ed__56(0);
		obj._003C_003E1__state = 0;
		obj.line = line;
		obj.from = from;
		obj.to = to;
		obj.seconds = seconds;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CFade_003Ed__57))]
	private IEnumerator Fade(CanvasGroup group, float to, float seconds = -1f)
	{
		_003CFade_003Ed__57 obj = new _003CFade_003Ed__57(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.group = group;
		obj.to = to;
		obj.seconds = seconds;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShowShots_003Ed__58))]
	private IEnumerator ShowShots(List<Sprite> shots)
	{
		_003CShowShots_003Ed__58 obj = new _003CShowShots_003Ed__58(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.shots = shots;
		return obj;
	}

	private static bool ClickedOutside(RectTransform except)
	{
		//IL_01bd: Expected I4, but got Obj
		if (!Input.GetKeyDown(KeyCode.Space) && !Input.GetKeyDown(KeyCode.Return))
		{
			if (!Input.GetMouseButtonDown(0))
			{
				return false;
			}
			if (except != null)
			{
				if ((object)except != null)
				{
					GameObject gameObject = except.gameObject;
					if ((object)gameObject != null)
					{
						if (!gameObject.activeInHierarchy)
						{
							goto IL_01a9;
						}
						Canvas componentInParent = except.GetComponentInParent<Canvas>();
						if ((object)componentInParent != null)
						{
							Canvas rootCanvas = componentInParent.rootCanvas;
							if ((object)rootCanvas != null)
							{
								Camera cam;
								if (rootCanvas.renderMode == RenderMode.ScreenSpaceOverlay)
								{
									cam = null;
								}
								else
								{
									Camera worldCamera = rootCanvas.worldCamera;
									cam = worldCamera;
								}
								Vector3 mousePosition = Input.mousePosition;
								Vector2 screenPoint = default;
								bool flag = RectTransformUtility.RectangleContainsScreenPoint(except, screenPoint, cam);
								return (byte)((flag ? 1u : 0u) ^ 1u) != 0;
							}
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}
		goto IL_01a9;
		IL_01a9:
		return true;
	}

	private unsafe Color Breathing(float t)
	{
		//IL_0022: Expected native int or pointer, but got VT
		float num = t * 3f;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
		Color color = default;
		float r = default;
		((Color*)(nint)color)->r = r;
		return color;
	}

	private unsafe void SetDots(List<Sprite> shots, int index)
	{
		//IL_0288: Expected Obj, but got Ref
		//IL_02a4: Expected Obj, but got Ref
		//IL_0304: Expected Obj, but got I4
		//IL_0324: Unknown result type (might be due to invalid IL or missing references)
		//IL_0329: Expected I4, but got Unknown
		//IL_04ee: Expected I, but got Obj
		//IL_04ac: Expected Obj, but got I4
		//IL_017b: Expected I, but got Obj
		//IL_018b: Expected Obj, but got I
		//IL_01b7: Expected I, but got Obj
		//IL_012f: Expected Obj, but got I4
		//IL_0145: Expected Obj, but got I
		//IL_015c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0161: Expected Obj, but got Unknown
		//IL_01d5: Expected Obj, but got I
		//IL_0202: Expected I, but got Obj
		//IL_0231: Expected I, but got Obj
		//IL_027b: Expected I, but got Obj
		IEnumerator enumerator = dotRow.GetEnumerator();
		object obj = default;
		object obj2 = default;
		object obj12 = default;
		int num7;
		int num8;
		object obj14 = default;
		Transform transform2 = default;
		while (true)
		{
			nint num;
			object obj9;
			if (obj != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				if (obj2 != null)
				{
					bool flag = obj == null;
					Transform transform = null;
					if (flag)
					{
						goto IL_047e;
					}
					object obj3 = obj;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v296 @ r10_v5+12E]");
					if ((nint)0 >= (nint)0)
					{
						goto IL_00fd;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v296 @ r10_v5+B0]");
					num = 0;
					int num2 = 0;
					while (true)
					{
						object obj4 = num2 + num2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v579 @ r8_v15 (Il2CppClass<UnityEngine.Transform>)+v536 @ rax_v58*8]");
						if (0 == (nint)typeof(IEnumerator))
						{
							break;
						}
						num2++;
						int num3 = num2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v296 @ r10_v5+12E]");
						if ((nint)num3 < (nint)0)
						{
							continue;
						}
						goto IL_00fd;
					}
					object obj5 = num2 + num2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v579 @ r8_v15 (Il2CppClass<UnityEngine.Transform>)+8+v572 @ rcx_v40*8]");
					object obj6 = (nint)0 + (nint)1;
					object obj7 = obj6 << 4;
					object obj8 = obj7 + 312;
					obj9 = obj8 + obj3;
					goto IL_04d6;
				}
				object obj10 = (object)(&obj);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
				object obj11 = (object)(&obj);
				obj11 = obj12;
				if (obj12 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				}
				GameObject gameObject = dotRow.gameObject;
				object obj13 = shots._size - 1;
				int num4 = shots._size ^ 1;
				int num5 = shots._size ^ obj13;
				int num6 = num4 & num5;
				bool flag2 = num6 < 0;
				bool flag3 = (nint)obj13 < 0;
				bool flag4 = obj13 == null;
				bool flag5 = flag3 == flag2;
				bool flag6 = !flag4;
				bool active = flag6 & flag5;
				gameObject.SetActive(active);
				num7 = 0;
				num8 = 0;
				break;
			}
			throw new NullReferenceException();
			IL_047e:
			throw new NullReferenceException();
			IL_00fd:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
			num = 1;
			obj9 = obj14;
			goto IL_04d6;
			IL_04d6:
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v580 @ rdx_v22] (should have been resolved before IL gen)");
			nint num9 = (nint)typeof(Transform);
			nint num10 = (nint)transform2;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v598 @ rdx_v24 (Il2CppClass<UnityEngine.Transform>)+130]");
			object obj15 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v624 @ r8_v16 (Il2CppClass<UnityEngine.Transform>)+130]");
			nint num11 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v598 @ rdx_v24 (Il2CppClass<UnityEngine.Transform>)+130]");
			bool flag7 = num11 < 0;
			nint num12 = (nint)typeof(Transform);
			if (!flag7)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v624 @ r8_v16 (Il2CppClass<UnityEngine.Transform>)+C8]");
				object obj16 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v655 @ rax_v47+FFFFFFF8+v611 @ rax_v46*8]");
				bool flag8 = 0 != (nint)typeof(Transform);
				num12 = (nint)typeof(Transform);
				if (!flag8)
				{
					GameObject gameObject2 = transform2.gameObject;
					bool flag9 = (object)gameObject2 == null;
					num12 = unchecked((nint)null);
					if (!flag9)
					{
						gameObject2.SetActive(value: false);
						GameObject obj17 = transform2.gameObject;
						UnityEngine.Object.Destroy(obj17);
						nint num13 = (nint)typeof(IEnumerator);
						continue;
					}
					throw new NullReferenceException();
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_047e;
		}
		object obj18 = default;
		Color normal = default;
		Color hover = default;
		Action onClick = default;
		while (num8 < shots._size)
		{
			int shot = num7;
			if (num7 != (nint)obj18)
			{
				Color color = subTextColor;
			}
			Action action = () =>
			{
				DemoShowcase demoShowcase = this;
				demoShowcase.requestedShot = shot;
			};
			Text text = NewTextButton(dotRow, "●", 22, normal, hover, onClick);
			GameObject gameObject3 = text.gameObject;
			LayoutElement layoutElement = gameObject3.AddComponent<LayoutElement>();
			layoutElement.minHeight = 36f;
			layoutElement.minWidth = 36f;
			num7++;
			nint num13 = 22;
			num8 = num7;
		}
	}

	[IteratorStateMachine(typeof(_003CWaitClick_003Ed__63))]
	private IEnumerator WaitClick(string hintKey, float lockSeconds, RectTransform except = null)
	{
		_003CWaitClick_003Ed__63 obj = new _003CWaitClick_003Ed__63(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.hintKey = hintKey;
		obj.lockSeconds = lockSeconds;
		obj.except = except;
		return obj;
	}

	private unsafe void ShowCard(string title, string sub, bool ending)
	{
		//IL_014f: Expected F4, but got I4
		//IL_03d8: Expected Obj, but got Ref
		//IL_03f4: Expected Obj, but got Ref
		//IL_05f4: Expected I, but got Obj
		//IL_0216: Expected Obj, but got I4
		//IL_02cb: Expected I, but got Obj
		//IL_02db: Expected Obj, but got I
		//IL_0307: Expected I, but got Obj
		//IL_0295: Expected Obj, but got I
		//IL_02ac: Unknown result type (might be due to invalid IL or missing references)
		//IL_02b1: Expected Obj, but got Unknown
		//IL_0224: Unknown result type (might be due to invalid IL or missing references)
		//IL_0229: Expected Obj, but got Unknown
		//IL_0325: Expected Obj, but got I
		//IL_0352: Expected I, but got Obj
		//IL_0381: Expected I, but got Obj
		//IL_04d5: Expected Obj, but got I
		//IL_03cb: Expected I4, but got Obj
		//IL_053c: Expected Obj, but got I
		GameObject gameObject = slideGroup.gameObject;
		gameObject.SetActive(value: false);
		GameObject gameObject2 = cardGroup.gameObject;
		gameObject2.SetActive(value: true);
		cardTitle.text = title;
		cardSub.text = sub;
		SetFont(cardTitle);
		SetFont(cardSub);
		GameObject gameObject3 = clickHint.gameObject;
		gameObject3.SetActive(value: true);
		GameObject gameObject4 = dotRow.gameObject;
		gameObject4.SetActive(value: false);
		cardGroup.blocksRaycasts = ending;
		cardGroup.interactable = ending;
		if (ending)
		{
			float num = 52f;
		}
		else
		{
			float num = 0f;
		}
		Vector2 anchoredPosition = default;
		cardContent.anchoredPosition = anchoredPosition;
		IEnumerator enumerator = linkRow.GetEnumerator();
		bool flag = ending;
		object obj = default;
		object obj2 = default;
		object obj14 = default;
		object obj15 = default;
		Transform transform2 = default;
		while (true)
		{
			nint num2;
			object obj11;
			if (obj != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				if (obj2 != null)
				{
					bool flag2 = obj == null;
					Transform transform = null;
					if (flag2)
					{
						goto IL_056d;
					}
					object obj3 = obj;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ r10_v7+12E]");
					if ((nint)0 >= (nint)0)
					{
						goto IL_024d;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ r10_v7+B0]");
					num2 = 0;
					object obj4 = 0;
					while (true)
					{
						object obj5 = obj4 + obj4;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v823 @ r8_v28 (Il2CppClass<UnityEngine.Transform>)+v780 @ rax_v79*8]");
						if (0 == (nint)typeof(IEnumerator))
						{
							break;
						}
						obj4++;
						object obj6 = obj4;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v518 @ r10_v7+12E]");
						if ((nint)obj6 < 0)
						{
							continue;
						}
						goto IL_024d;
					}
					object obj7 = obj4 + obj4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v823 @ r8_v28 (Il2CppClass<UnityEngine.Transform>)+8+v816 @ rcx_v58*8]");
					object obj8 = (nint)0 + (nint)1;
					object obj9 = obj8 << 4;
					object obj10 = obj9 + 312;
					obj11 = obj10 + obj3;
					goto IL_05dc;
				}
				object obj12 = (object)(&obj);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
				object obj13 = (object)(&obj);
				obj13 = obj14;
				if (obj14 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				}
				GameObject gameObject5 = linkRow.gameObject;
				gameObject5.SetActive(ending);
				if (ending)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					break;
				}
				return;
			}
			throw new NullReferenceException();
			IL_056d:
			throw new NullReferenceException();
			IL_024d:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
			num2 = 1;
			obj11 = obj15;
			goto IL_05dc;
			IL_05dc:
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v824 @ rdx_v40] (should have been resolved before IL gen)");
			nint num3 = (nint)typeof(Transform);
			nint num4 = (nint)transform2;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v842 @ rdx_v42 (Il2CppClass<UnityEngine.Transform>)+130]");
			object obj16 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v868 @ r8_v29 (Il2CppClass<UnityEngine.Transform>)+130]");
			nint num5 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v842 @ rdx_v42 (Il2CppClass<UnityEngine.Transform>)+130]");
			bool flag3 = num5 < 0;
			nint num6 = (nint)typeof(Transform);
			if (!flag3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v868 @ r8_v29 (Il2CppClass<UnityEngine.Transform>)+C8]");
				object obj17 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v900 @ rax_v68+FFFFFFF8+v855 @ rax_v67*8]");
				bool flag4 = 0 != (nint)typeof(Transform);
				num6 = (nint)typeof(Transform);
				if (!flag4)
				{
					GameObject gameObject6 = transform2.gameObject;
					bool flag5 = (object)gameObject6 == null;
					num6 = unchecked((nint)null);
					if (!flag5)
					{
						gameObject6.SetActive(value: false);
						GameObject obj18 = transform2.gameObject;
						UnityEngine.Object.Destroy(obj18);
						flag = (byte)(int)typeof(IEnumerator) != 0;
						continue;
					}
					throw new NullReferenceException();
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_056d;
		}
		List<object>.Enumerator enumerator2 = default;
		object obj19 = default;
		Color normal = default;
		Color hover = default;
		Action onClick = default;
		while (true)
		{
			if (enumerator2.MoveNext())
			{
				_003C_003Ec__DisplayClass64_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass64_0();
				if (obj19 != null)
				{
					if (CS_0024_003C_003E8__locals4 == null)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v955 @ stack_-98+18]");
					CS_0024_003C_003E8__locals4.url = (string)0;
					if (!string.IsNullOrEmpty(CS_0024_003C_003E8__locals4.url))
					{
						Action action = () =>
						{
							Application.OpenURL(CS_0024_003C_003E8__locals4.url);
						};
						RectTransform parent = linkRow;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v955 @ stack_-98+10]");
						Text text = NewTextButton(parent, (string)0, 32, normal, hover, onClick);
						flag = true;
					}
					continue;
				}
				throw new NullReferenceException();
			}
			((List<Link>.Enumerator*)(&enumerator2))->Dispose();
			return;
		}
		throw new NullReferenceException();
	}

	private unsafe void ShowSlide(Slide slide, Color accent, List<Sprite> shots)
	{
		//IL_0117: Expected VT, but got Ref
		//IL_0153: Expected VT, but got Ref
		//IL_0168: Expected VT, but got Ref
		//IL_01a7: Expected VT, but got Ref
		GameObject gameObject = cardGroup.gameObject;
		gameObject.SetActive(value: false);
		GameObject gameObject2 = slideGroup.gameObject;
		gameObject2.SetActive(value: true);
		GameObject gameObject3 = clickHint.gameObject;
		gameObject3.SetActive(value: true);
		Sprite sprite2;
		if (shots._size > 0)
		{
			Sprite sprite = shots[0];
			sprite2 = sprite;
		}
		else
		{
			sprite2 = null;
		}
		slideImage.sprite = sprite2;
		if (sprite2 != null)
		{
		}
		Vector3 vector = default;
		slideImage.color = (Color)(&vector);
		GameObject gameObject4 = slideImageNext.gameObject;
		gameObject4.SetActive(value: false);
		zoomRoot.localScale = (Vector3)(&vector);
		slideAccent.color = (Color)(&vector);
		string text = UIText.Get(slide.titleKey);
		slideTitle.text = text;
		float num = default;
		slideTitle.color = (Color)(&num);
		string text2 = UIText.Get(slide.captionKey);
		slideCaption.text = text2;
		SetFont(slideTitle);
		SetFont(slideCaption);
	}

	private void GoToTitle()
	{
		cardGroup.interactable = false;
		if (!(FadeInOut.Instance != null))
		{
			SceneManager.LoadScene(titleSceneName);
		}
		else
		{
			FadeInOut.Instance.FadeOutAndLoadScene(titleSceneName);
		}
	}

	private unsafe void Build()
	{
		//IL_0008: Expected Obj, but got Ref
		//IL_0284: Expected VT, but got Obj
		//IL_02a4: Expected I, but got Obj
		//IL_02d4: Expected I, but got Obj
		//IL_02f8: Expected I, but got Obj
		//IL_0311: Expected I4, but got Obj
		//IL_00ed: Expected I, but got Obj
		//IL_03b5: Expected VT, but got Obj
		//IL_2a43: Expected I4, but got Obj
		//IL_0248: Unknown result type (might be due to invalid IL or missing references)
		//IL_024d: Expected Obj, but got Unknown
		//IL_03d2: Expected I, but got Obj
		//IL_013e: Expected I, but got Obj
		//IL_03f6: Expected I, but got Obj
		//IL_040f: Expected I4, but got Obj
		//IL_0494: Expected VT, but got Obj
		//IL_2a64: Expected I4, but got Obj
		//IL_0195: Expected I, but got Obj
		//IL_04b1: Expected I, but got Obj
		//IL_04d5: Expected I, but got Obj
		//IL_04ee: Expected I4, but got Obj
		//IL_01e0: Expected I, but got VT
		//IL_01e8: Expected Obj, but got VT
		//IL_2a85: Expected I4, but got Obj
		//IL_0594: Expected VT, but got I4
		//IL_05a5: Expected I, but got Obj
		//IL_0229: Expected I, but got Obj
		//IL_2ab5: Expected VT, but got I4
		//IL_2acb: Expected I, but got Obj
		//IL_066a: Expected VT, but got I4
		//IL_0674: Expected I, but got Obj
		//IL_2f2e: Expected VT, but got F4
		//IL_2f2e: Expected VT, but got F4
		//IL_2f5a: Expected VT, but got F4
		//IL_2f63: Expected VT, but got I4
		//IL_2f6b: Expected Obj, but got F4
		//IL_06af: Expected VT, but got I4
		//IL_06b9: Expected I, but got Obj
		//IL_06f3: Expected I, but got Obj
		//IL_0701: Expected VT, but got Ref
		//IL_071b: Expected VT, but got I
		//IL_072b: Expected Obj, but got I
		//IL_0897: Expected VT, but got Obj
		//IL_08af: Expected I, but got Obj
		//IL_08df: Expected I, but got Obj
		//IL_084c: Expected VT, but got F4
		//IL_086b: Expected VT, but got F4
		//IL_0903: Expected I, but got Obj
		//IL_091c: Expected I4, but got Obj
		//IL_09b1: Expected VT, but got Obj
		//IL_2b10: Expected I4, but got Obj
		//IL_09ce: Expected I, but got Obj
		//IL_09f2: Expected I, but got Obj
		//IL_0a0b: Expected I4, but got Obj
		//IL_2b31: Expected I4, but got Obj
		//IL_0ac1: Expected VT, but got I4
		//IL_0ad2: Expected I, but got Obj
		//IL_0b0d: Expected VT, but got I4
		//IL_0b23: Expected I, but got Obj
		//IL_2b61: Expected VT, but got I4
		//IL_2b77: Expected I, but got Obj
		//IL_2fa8: Expected VT, but got F4
		//IL_2fa8: Expected VT, but got F4
		//IL_0bad: Expected VT, but got F4
		//IL_0bb6: Expected VT, but got I4
		//IL_0bbe: Expected Obj, but got F4
		//IL_0bc6: Expected I, but got Obj
		//IL_0c20: Expected VT, but got Obj
		//IL_0c48: Expected VT, but got F4
		//IL_0c51: Expected VT, but got I4
		//IL_0c5b: Expected I, but got Obj
		//IL_0c8b: Expected I, but got Obj
		//IL_0d44: Expected VT, but got F4
		//IL_0d4d: Expected VT, but got I4
		//IL_0caf: Expected I, but got Obj
		//IL_0cc8: Expected I4, but got Obj
		//IL_0cf3: Expected VT, but got F4
		//IL_0cfc: Expected VT, but got I4
		//IL_2b93: Expected I4, but got Obj
		//IL_0db1: Expected VT, but got F4
		//IL_0dba: Expected VT, but got I4
		//IL_0dcb: Expected I, but got Obj
		//IL_0e1e: Expected VT, but got F4
		//IL_0e27: Expected VT, but got I4
		//IL_0e37: Expected I, but got Obj
		//IL_2fd7: Expected VT, but got F4
		//IL_2fd7: Expected VT, but got F4
		//IL_3003: Expected VT, but got F4
		//IL_0e94: Expected VT, but got F4
		//IL_0ec3: Expected F4, but got VT
		//IL_0ec3: Expected VT, but got F4
		//IL_0ec3: Expected VT, but got F4
		//IL_0ef3: Expected VT, but got Obj
		//IL_0f24: Expected VT, but got F4
		//IL_0f2c: Expected VT, but got F4
		//IL_0f34: Expected Obj, but got F4
		//IL_0f39: Expected I, but got Obj
		//IL_0f69: Expected I, but got Obj
		//IL_1036: Expected VT, but got F4
		//IL_103e: Expected VT, but got F4
		//IL_1046: Expected Obj, but got F4
		//IL_0f8d: Expected I, but got Obj
		//IL_0fa6: Expected I4, but got Obj
		//IL_0fda: Expected VT, but got F4
		//IL_0fe2: Expected VT, but got F4
		//IL_0fea: Expected Obj, but got F4
		//IL_107d: Expected VT, but got Obj
		//IL_2bb9: Expected I4, but got Obj
		//IL_109a: Expected I, but got Obj
		//IL_1167: Expected VT, but got F4
		//IL_116f: Expected VT, but got F4
		//IL_1177: Expected Obj, but got F4
		//IL_10be: Expected I, but got Obj
		//IL_10d7: Expected I4, but got Obj
		//IL_110b: Expected VT, but got F4
		//IL_1113: Expected VT, but got F4
		//IL_111b: Expected Obj, but got F4
		//IL_2bda: Expected I4, but got Obj
		//IL_11df: Expected VT, but got F4
		//IL_11e8: Expected VT, but got I4
		//IL_11f9: Expected I, but got Obj
		//IL_1244: Expected VT, but got F4
		//IL_124d: Expected VT, but got I4
		//IL_1263: Expected I, but got Obj
		//IL_2c1a: Expected VT, but got F4
		//IL_2c23: Expected VT, but got I4
		//IL_2c39: Expected I, but got Obj
		//IL_3037: Expected VT, but got F4
		//IL_3037: Expected VT, but got F4
		//IL_1300: Expected VT, but got F4
		//IL_1309: Expected VT, but got I4
		//IL_1311: Expected Obj, but got F4
		//IL_1319: Expected I, but got Obj
		//IL_1380: Expected VT, but got F4
		//IL_13b4: Expected VT, but got F4
		//IL_13b4: Expected VT, but got F4
		//IL_13fb: Expected VT, but got F4
		//IL_1403: Expected VT, but got F4
		//IL_140b: Expected Obj, but got F4
		//IL_1413: Expected I, but got Obj
		//IL_1459: Expected VT, but got F4
		//IL_1461: Expected VT, but got F4
		//IL_1469: Expected Obj, but got F4
		//IL_146e: Expected I, but got Obj
		//IL_1489: Expected VT, but got F4
		//IL_14b4: Expected VT, but got F4
		//IL_14bc: Expected VT, but got F4
		//IL_14c9: Expected I, but got F4
		//IL_1519: Expected VT, but got F4
		//IL_1521: Expected VT, but got F4
		//IL_152b: Expected I, but got Obj
		//IL_157b: Expected VT, but got F4
		//IL_15be: Expected VT, but got Obj
		//IL_15ef: Expected VT, but got F4
		//IL_15f7: Expected VT, but got F4
		//IL_1601: Expected I, but got Obj
		//IL_1631: Expected I, but got Obj
		//IL_16f3: Expected VT, but got F4
		//IL_16fb: Expected VT, but got F4
		//IL_1655: Expected I, but got Obj
		//IL_166e: Expected I4, but got Obj
		//IL_16a2: Expected VT, but got F4
		//IL_16aa: Expected VT, but got F4
		//IL_172f: Expected VT, but got Obj
		//IL_2c55: Expected I4, but got Obj
		//IL_174c: Expected I, but got Obj
		//IL_180e: Expected VT, but got F4
		//IL_1816: Expected VT, but got F4
		//IL_1770: Expected I, but got Obj
		//IL_1789: Expected I4, but got Obj
		//IL_17bd: Expected VT, but got F4
		//IL_17c5: Expected VT, but got F4
		//IL_2c76: Expected I4, but got Obj
		//IL_187b: Expected VT, but got F4
		//IL_1884: Expected VT, but got I4
		//IL_1895: Expected I, but got Obj
		//IL_18e0: Expected VT, but got F4
		//IL_18e9: Expected VT, but got I4
		//IL_18ff: Expected I, but got Obj
		//IL_2cb6: Expected VT, but got F4
		//IL_2cbf: Expected VT, but got I4
		//IL_2cd5: Expected I, but got Obj
		//IL_3074: Expected VT, but got F4
		//IL_3074: Expected VT, but got F4
		//IL_1992: Expected VT, but got F4
		//IL_199b: Expected VT, but got I4
		//IL_19a3: Expected Obj, but got F4
		//IL_19ab: Expected I, but got Obj
		//IL_1a05: Expected VT, but got Obj
		//IL_1a36: Expected VT, but got F4
		//IL_1a3f: Expected VT, but got I4
		//IL_1a49: Expected I, but got Obj
		//IL_1a79: Expected I, but got Obj
		//IL_1b44: Expected VT, but got F4
		//IL_1b4d: Expected VT, but got I4
		//IL_1a9d: Expected I, but got Obj
		//IL_1ab6: Expected I4, but got Obj
		//IL_1aea: Expected VT, but got F4
		//IL_1af3: Expected VT, but got I4
		//IL_2cf1: Expected I4, but got Obj
		//IL_1bba: Expected VT, but got F4
		//IL_1bc3: Expected VT, but got I4
		//IL_1bd4: Expected I, but got Obj
		//IL_1c1f: Expected VT, but got F4
		//IL_1c28: Expected VT, but got I4
		//IL_1c3e: Expected I, but got Obj
		//IL_2d31: Expected VT, but got F4
		//IL_2d3a: Expected VT, but got I4
		//IL_2d50: Expected I, but got Obj
		//IL_1cb3: Expected VT, but got F4
		//IL_1cb3: Expected VT, but got F4
		//IL_30c1: Expected VT, but got F4
		//IL_30c1: Expected VT, but got F4
		//IL_3101: Expected VT, but got F4
		//IL_310a: Expected VT, but got I4
		//IL_3117: Expected I, but got Obj
		//IL_1cf3: Expected VT, but got F4
		//IL_1cfc: Expected VT, but got I4
		//IL_1d06: Expected I, but got Obj
		//IL_1d52: Expected VT, but got F4
		//IL_1d5b: Expected VT, but got I4
		//IL_1dba: Expected VT, but got Obj
		//IL_1dec: Expected VT, but got F4
		//IL_1df5: Expected VT, but got I4
		//IL_1dff: Expected I, but got Obj
		//IL_1e2f: Expected I, but got Obj
		//IL_1efc: Expected VT, but got F4
		//IL_1f05: Expected VT, but got I4
		//IL_1e53: Expected I, but got Obj
		//IL_1e6c: Expected I4, but got Obj
		//IL_1ea1: Expected VT, but got F4
		//IL_1eaa: Expected VT, but got I4
		//IL_1f41: Expected VT, but got Obj
		//IL_2d6c: Expected I4, but got Obj
		//IL_1f5e: Expected I, but got Obj
		//IL_202b: Expected VT, but got F4
		//IL_2034: Expected VT, but got I4
		//IL_1f82: Expected I, but got Obj
		//IL_1f9b: Expected I4, but got Obj
		//IL_1fd0: Expected VT, but got F4
		//IL_1fd9: Expected VT, but got I4
		//IL_2070: Expected VT, but got Obj
		//IL_2d8d: Expected I4, but got Obj
		//IL_208d: Expected I, but got Obj
		//IL_215a: Expected VT, but got F4
		//IL_2163: Expected VT, but got I4
		//IL_20b1: Expected I, but got Obj
		//IL_20ca: Expected I4, but got Obj
		//IL_20ff: Expected VT, but got F4
		//IL_2108: Expected VT, but got I4
		//IL_2dae: Expected I4, but got Obj
		//IL_21d1: Expected VT, but got F4
		//IL_21da: Expected VT, but got I4
		//IL_21eb: Expected I, but got Obj
		//IL_2237: Expected VT, but got F4
		//IL_2240: Expected VT, but got I4
		//IL_2dd7: Expected I, but got Obj
		//IL_2e0d: Expected VT, but got F4
		//IL_2e16: Expected VT, but got I4
		//IL_2e2c: Expected I, but got Obj
		//IL_314e: Expected VT, but got F4
		//IL_314e: Expected VT, but got F4
		//IL_315b: Expected VT, but got F4
		//IL_3168: Expected VT, but got F4
		//IL_22f9: Expected VT, but got F4
		//IL_2302: Expected VT, but got I4
		//IL_232b: Expected I, but got Obj
		//IL_2339: Expected VT, but got Ref
		//IL_2349: Expected VT, but got I
		//IL_2366: Expected VT, but got I
		//IL_2376: Expected Obj, but got I
		//IL_23a0: Expected VT, but got Obj
		//IL_23cf: Expected I, but got Obj
		//IL_23ff: Expected I, but got Obj
		//IL_2423: Expected I, but got Obj
		//IL_243c: Expected I4, but got Obj
		//IL_2e48: Expected I4, but got Obj
		//IL_2527: Expected VT, but got I4
		//IL_2538: Expected I, but got Obj
		//IL_2e91: Expected VT, but got I4
		//IL_2ea7: Expected I, but got Obj
		//IL_2587: Expected I, but got Obj
		//IL_263a: Expected VT, but got I4
		//IL_25f3: Expected I, but got Obj
		//IL_2edf: Expected VT, but got I4
		//IL_2ef5: Expected I, but got Obj
		//IL_2609: Expected I, but got Obj
		//IL_31a8: Expected VT, but got F4
		//IL_31a8: Expected VT, but got F4
		//IL_31d6: Expected VT, but got F4
		//IL_31d6: Expected VT, but got F4
		//IL_3212: Expected VT, but got F4
		//IL_3212: Expected VT, but got F4
		//IL_324a: Expected VT, but got F4
		//IL_3252: Expected VT, but got F4
		//IL_325a: Expected Obj, but got F4
		//IL_3262: Expected I, but got Obj
		//IL_26aa: Expected VT, but got F4
		//IL_26b2: Expected VT, but got F4
		//IL_26ba: Expected Obj, but got F4
		//IL_26bf: Expected I, but got Obj
		//IL_2706: Expected VT, but got F4
		//IL_2706: Expected VT, but got F4
		//IL_274d: Expected VT, but got F4
		//IL_2755: Expected VT, but got F4
		//IL_275d: Expected Obj, but got F4
		//IL_2765: Expected I, but got Obj
		//IL_27aa: Expected VT, but got F4
		//IL_27b2: Expected VT, but got F4
		//IL_27ba: Expected Obj, but got F4
		//IL_27bf: Expected I, but got Obj
		//IL_27da: Expected VT, but got F4
		//IL_280e: Expected VT, but got F4
		//IL_2816: Expected VT, but got F4
		//IL_2823: Expected I, but got F4
		//IL_2868: Expected VT, but got F4
		//IL_2870: Expected VT, but got F4
		//IL_287a: Expected I, but got Obj
		//IL_2895: Expected VT, but got F4
		//IL_28bf: Expected VT, but got F4
		//IL_28fc: Expected VT, but got F4
		//IL_2904: Expected VT, but got F4
		//IL_2914: Expected I, but got Obj
		//IL_2966: Expected VT, but got F4
		//IL_2993: Expected F4, but got VT
		//IL_2993: Expected VT, but got F4
		//IL_2993: Expected VT, but got F4
		//IL_29d0: Expected VT, but got F4
		object obj2 = default;
		object obj = (object)(&obj2);
		Canvas[] array = UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None);
		bool flag = array == null;
		nint num = 0;
		Graphic graphic = null;
		Type[] array3 = default;
		Type[] array2 = array3;
		Transform transform = null;
		nint num2 = 0;
		Transform transform2 = null;
		Graphic graphic2 = null;
		if (!flag)
		{
			object obj4 = default;
			float num8 = default;
			Vector2 vector3 = default;
			int size = default;
			Color color2 = default;
			TextAnchor alignment = default;
			while (true)
			{
				bool flag2 = (nint)transform2 >= array.Length;
				UnityEngine.Object obj3 = null;
				Canvas[] array4;
				if (!flag2)
				{
					bool flag3 = (nint)transform >= array.Length;
					array4 = array;
					if (flag3)
					{
						goto IL_29e4;
					}
					bool flag4 = (object)array[(object)transform] == null;
					array3 = array2;
					num = num2;
					graphic = graphic2;
					if (flag4)
					{
						break;
					}
					bool isRootCanvas = array[(object)transform].isRootCanvas;
					bool flag5 = !isRootCanvas;
					num2 = unchecked((nint)null);
					graphic2 = (Graphic)(object)array[(object)transform];
					if (flag5)
					{
						goto IL_023f;
					}
					GameObject gameObject = array[(object)transform].gameObject;
					bool flag6 = (object)gameObject == null;
					array3 = array2;
					num = unchecked((nint)null);
					graphic = (Graphic)(object)array[(object)transform];
					if (flag6)
					{
						break;
					}
					Scene scene = gameObject.scene;
					GameObject gameObject2 = base.gameObject;
					bool flag7 = (object)gameObject2 == null;
					array3 = array2;
					num = unchecked((nint)null);
					graphic = (Graphic)(object)this;
					if (flag7)
					{
						break;
					}
					Scene scene2 = gameObject2.scene;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B8AB00");
					bool flag8 = obj4 == null;
					array2 = null;
					num2 = (nint)scene2;
					graphic2 = (Graphic)scene;
					if (flag8)
					{
						goto IL_023f;
					}
					CanvasScaler component = array[(object)transform].GetComponent<CanvasScaler>();
					bool flag9 = component == null;
					array2 = null;
					num2 = unchecked((nint)null);
					graphic2 = (Graphic)(object)component;
					if (flag9)
					{
						goto IL_023f;
					}
					obj3 = array[(object)transform];
					array2 = null;
				}
				Type[] array5 = new Type[3];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag10 = array5 == null;
				array3 = array2;
				num = unchecked((nint)null);
				graphic = (Graphic)(object)typeof(RectTransform);
				if (flag10)
				{
					break;
				}
				bool flag11 = (object)typeFromHandle == null;
				nint num3 = unchecked((nint)null);
				Graphic graphic3 = (Graphic)(object)typeof(RectTransform);
				if (!flag11)
				{
					nint num4 = (nint)array5;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1655 @ rdx_v249 (Il2CppClass<System.Type[]>)+40]");
					num3 = 0;
					Canvas[] array6 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle);
					bool flag12 = array6 == null;
					graphic3 = (Graphic)(object)typeFromHandle;
					array4 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1655 @ rdx_v249 (Il2CppClass<System.Type[]>)+40]");
					num2 = 0;
					graphic2 = (Graphic)(object)typeFromHandle;
					if (flag12)
					{
						Canvas[] array7 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)graphic2);
						throw array7;
					}
				}
				bool flag13 = array5.Length <= 0;
				array4 = array;
				num2 = num3;
				graphic2 = graphic3;
				Transform transform4;
				Transform transform10;
				Transform transform14;
				Canvas[] array41;
				float num14;
				float num9;
				Vector2 vector2;
				Vector2 vector;
				if (!flag13)
				{
					array5[0] = typeFromHandle;
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
					bool flag14 = (object)typeFromHandle2 == null;
					num2 = unchecked((nint)null);
					graphic2 = (Graphic)(object)typeof(Image);
					if (!flag14)
					{
						nint num5 = (nint)array5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1923 @ rdx_v247 (Il2CppClass<System.Type[]>)+40]");
						num2 = 0;
						Canvas[] array8 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle2);
						bool flag15 = array8 == null;
						graphic2 = (Graphic)(object)typeFromHandle2;
						array4 = array;
						Canvas[] array9 = (Canvas[])(object)typeFromHandle2;
						if (flag15)
						{
							Canvas[] array10 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)array9);
							throw array10;
						}
					}
					bool flag16 = array5.Length <= 1;
					array4 = array;
					if (!flag16)
					{
						array5[1] = typeFromHandle2;
						Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
						bool flag17 = (object)typeFromHandle3 == null;
						num2 = unchecked((nint)null);
						graphic2 = (Graphic)(object)typeof(CanvasGroup);
						if (!flag17)
						{
							nint num6 = (nint)array5;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2143 @ rdx_v245 (Il2CppClass<System.Type[]>)+40]");
							num2 = 0;
							Canvas[] array11 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle3);
							bool flag18 = array11 == null;
							graphic2 = (Graphic)(object)typeFromHandle3;
							array4 = array;
							Type type = typeFromHandle3;
							if (flag18)
							{
								Canvas[] array12 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type);
								throw array12;
							}
						}
						bool flag19 = array5.Length <= 2;
						array4 = array;
						if (!flag19)
						{
							array5[2] = typeFromHandle3;
							GameObject gameObject3 = new GameObject("DemoShowcase", array5);
							bool flag20 = (object)gameObject3 == null;
							vector = (Vector2)0;
							array3 = array5;
							num = unchecked((nint)"DemoShowcase");
							graphic = (Graphic)(object)gameObject3;
							if (flag20)
							{
								break;
							}
							Transform transform3 = gameObject3.transform;
							bool flag21 = (object)transform3 == null;
							transform4 = null;
							if (!flag21)
							{
								bool flag22 = (object)transform3.GetType() != typeof(RectTransform);
								transform4 = null;
								if (!flag22)
								{
									transform4 = transform3;
								}
								bool flag23 = (object)transform4 == null;
								vector = (Vector2)0;
								array3 = array5;
								nint num7 = (nint)typeof(RectTransform);
								if (flag23)
								{
									goto IL_2f12;
								}
							}
							if (obj3 != null)
							{
								bool flag24 = (object)obj3 == null;
								vector = (Vector2)0;
								array3 = null;
								num = unchecked((nint)null);
								graphic = (Graphic)obj3;
								if (flag24)
								{
									break;
								}
								Transform parent = ((Component)obj3).transform;
								bool flag25 = (object)transform4 == null;
								vector = (Vector2)0;
								array3 = null;
								num = unchecked((nint)null);
								graphic = (Graphic)obj3;
								if (flag25)
								{
									break;
								}
								transform4.SetParent(parent, worldPositionStays: false);
							}
							Stretch((RectTransform)transform4, (Vector2)num8, (Vector2)num8);
							Image component2 = gameObject3.GetComponent<Image>();
							bool flag26 = (object)component2 == null;
							num9 = num8;
							vector2 = (Vector2)num8;
							vector = (Vector2)0;
							array3 = (Type[])num8;
							num = 0;
							graphic = (Graphic)(object)gameObject3;
							if (flag26)
							{
								break;
							}
							nint num10 = (nint)component2;
							Color color = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 89));
							vector2 = (Vector2)backgroundColor;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2851 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
							vector = (Vector2)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2851 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
							array3 = (Type[])0;
							_ = backgroundColor;
							component2.color = color;
							Canvas canvas = gameObject3.AddComponent<Canvas>();
							bool flag27 = (object)canvas == null;
							num9 = num8;
							num = 0;
							graphic = (Graphic)(object)gameObject3;
							if (flag27)
							{
								break;
							}
							canvas.overrideSorting = true;
							canvas.sortingOrder = 500;
							bool flag28 = obj3 == null;
							bool flag29 = !flag28;
							num9 = num8;
							array3 = null;
							if (!flag29)
							{
								canvas.renderMode = RenderMode.ScreenSpaceOverlay;
								CanvasScaler canvasScaler = gameObject3.AddComponent<CanvasScaler>();
								bool flag30 = (object)canvasScaler == null;
								num9 = num8;
								array3 = null;
								num = 0;
								graphic = (Graphic)(object)gameObject3;
								if (flag30)
								{
									break;
								}
								canvasScaler.m_UiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
								canvasScaler.referenceResolution = (Vector2)num8;
								canvasScaler.m_ScreenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
								num9 = 1080f;
								vector2 = (Vector2)num8;
								array3 = null;
							}
							GraphicRaycaster graphicRaycaster = gameObject3.AddComponent<GraphicRaycaster>();
							CanvasGroup component3 = gameObject3.GetComponent<CanvasGroup>();
							rootGroup = component3;
							Type[] array13 = new Type[2];
							Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
							bool flag31 = array13 == null;
							num = unchecked((nint)null);
							graphic = (Graphic)(object)typeof(RectTransform);
							if (flag31)
							{
								break;
							}
							bool flag32 = (object)typeFromHandle4 == null;
							num2 = unchecked((nint)null);
							graphic2 = (Graphic)(object)typeof(RectTransform);
							if (!flag32)
							{
								nint num11 = (nint)array13;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3247 @ rdx_v238 (Il2CppClass<System.Type[]>)+40]");
								num2 = 0;
								Canvas[] array14 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle4);
								bool flag33 = array14 == null;
								graphic2 = (Graphic)(object)typeFromHandle4;
								array2 = array3;
								array4 = array;
								Type type2 = typeFromHandle4;
								if (flag33)
								{
									Canvas[] array15 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type2);
									throw array15;
								}
							}
							bool flag34 = array13.Length <= 0;
							array2 = array3;
							array4 = array;
							if (!flag34)
							{
								array13[0] = typeFromHandle4;
								Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
								bool flag35 = (object)typeFromHandle5 == null;
								num2 = unchecked((nint)null);
								graphic2 = (Graphic)(object)typeof(CanvasGroup);
								if (!flag35)
								{
									nint num12 = (nint)array13;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3288 @ rdx_v236 (Il2CppClass<System.Type[]>)+40]");
									num2 = 0;
									Canvas[] array16 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle5);
									bool flag36 = array16 == null;
									graphic2 = (Graphic)(object)typeFromHandle5;
									array2 = array3;
									array4 = array;
									Type type3 = typeFromHandle5;
									if (flag36)
									{
										Canvas[] array17 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type3);
										throw array17;
									}
								}
								bool flag37 = array13.Length <= 1;
								array2 = array3;
								array4 = array;
								if (!flag37)
								{
									array13[1] = typeFromHandle5;
									GameObject gameObject4 = new GameObject("Card", array13);
									bool flag38 = (object)gameObject4 == null;
									vector = (Vector2)0;
									array3 = array13;
									num = unchecked((nint)"Card");
									graphic = (Graphic)(object)gameObject4;
									if (flag38)
									{
										break;
									}
									Transform transform5 = gameObject4.transform;
									bool flag39 = (object)transform5 == null;
									vector = (Vector2)0;
									array3 = array13;
									num = (nint)typeof(RectTransform);
									graphic = (Graphic)(object)gameObject4;
									if (flag39)
									{
										break;
									}
									bool flag40 = (object)transform5.GetType() != typeof(RectTransform);
									Transform transform6 = null;
									if (!flag40)
									{
										transform6 = transform5;
									}
									bool flag41 = (object)transform6 == null;
									vector = (Vector2)0;
									array3 = array13;
									nint num7 = (nint)typeof(RectTransform);
									if (flag41)
									{
										goto IL_2f87;
									}
									transform6.SetParent(transform4, worldPositionStays: false);
									Stretch((RectTransform)transform6, (Vector2)num8, (Vector2)num8);
									CanvasGroup canvasGroup = (cardGroup = gameObject4.GetComponent<CanvasGroup>());
									bool flag42 = (object)cardGroup == null;
									num9 = num8;
									vector2 = (Vector2)num8;
									vector = (Vector2)0;
									array3 = (Type[])num8;
									num = (nint)canvasGroup;
									graphic = (Graphic)(object)cardGroup;
									if (flag42)
									{
										break;
									}
									cardGroup.blocksRaycasts = false;
									cardGroup.interactable = false;
									Type[] array18 = new Type[1];
									Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
									bool flag43 = array18 == null;
									num9 = num8;
									vector2 = (Vector2)num8;
									vector = (Vector2)0;
									array3 = null;
									num = unchecked((nint)null);
									graphic = (Graphic)(object)typeof(RectTransform);
									if (flag43)
									{
										break;
									}
									bool flag44 = (object)typeFromHandle6 == null;
									num2 = unchecked((nint)null);
									graphic2 = (Graphic)(object)typeof(RectTransform);
									if (!flag44)
									{
										nint num13 = (nint)array18;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3386 @ rdx_v234 (Il2CppClass<System.Type[]>)+40]");
										num2 = 0;
										Canvas[] array19 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle6);
										bool flag45 = array19 == null;
										graphic2 = (Graphic)(object)typeFromHandle6;
										num9 = num8;
										vector2 = (Vector2)num8;
										vector = (Vector2)0;
										array2 = null;
										array4 = (Canvas[])(object)typeFromHandle6;
										Type type4 = typeFromHandle6;
										if (flag45)
										{
											Canvas[] array20 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type4);
											throw array20;
										}
									}
									bool flag46 = array18.Length <= 0;
									num9 = num8;
									vector2 = (Vector2)num8;
									vector = (Vector2)0;
									array2 = null;
									array4 = (Canvas[])(object)typeFromHandle6;
									if (!flag46)
									{
										array18[0] = typeFromHandle6;
										GameObject gameObject5 = new GameObject("Content", array18);
										bool flag47 = (object)gameObject5 == null;
										num9 = num8;
										vector2 = (Vector2)num8;
										vector = (Vector2)0;
										array3 = array18;
										num = unchecked((nint)"Content");
										graphic = (Graphic)(object)gameObject5;
										if (flag47)
										{
											break;
										}
										RectTransform rectTransform = (cardContent = gameObject5.GetComponent<RectTransform>());
										bool flag48 = (object)cardContent == null;
										num9 = num8;
										vector2 = (Vector2)num8;
										vector = (Vector2)0;
										array3 = array18;
										num = (nint)rectTransform;
										graphic = (Graphic)(object)cardContent;
										if (flag48)
										{
											break;
										}
										cardContent.SetParent(transform6, worldPositionStays: false);
										Stretch(cardContent, (Vector2)num8, (Vector2)num8);
										_ = textColor;
										Text text = NewText("Title", cardContent, (Vector2)num8, vector3, size, color2, alignment);
										cardTitle = text;
										_ = subTextColor;
										Text text2 = NewText("Sub", cardContent, (Vector2)num8, vector3, size, color2, alignment);
										cardSub = text2;
										RectTransform rectTransform2 = NewRow("Links", cardContent, (Vector2)num8, (Vector2)num8, (float)vector3);
										linkRow = rectTransform2;
										Type[] array21 = new Type[2];
										Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
										bool flag49 = array21 == null;
										num14 = 0.33f;
										num9 = num8;
										vector2 = (Vector2)num8;
										vector = (Vector2)num8;
										array3 = (Type[])num8;
										num = unchecked((nint)null);
										graphic = (Graphic)(object)typeof(RectTransform);
										if (flag49)
										{
											break;
										}
										bool flag50 = (object)typeFromHandle7 == null;
										num2 = unchecked((nint)null);
										graphic2 = (Graphic)(object)typeof(RectTransform);
										if (!flag50)
										{
											nint num15 = (nint)array21;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3547 @ rdx_v232 (Il2CppClass<System.Type[]>)+40]");
											num2 = 0;
											Canvas[] array22 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle7);
											bool flag51 = array22 == null;
											graphic2 = (Graphic)(object)typeFromHandle7;
											num14 = 0.33f;
											num9 = num8;
											vector2 = (Vector2)num8;
											vector = (Vector2)num8;
											array2 = (Type[])num8;
											array4 = (Canvas[])(object)gameObject5;
											Type type5 = typeFromHandle7;
											if (flag51)
											{
												Canvas[] array23 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type5);
												throw array23;
											}
										}
										bool flag52 = array21.Length <= 0;
										num14 = 0.33f;
										num9 = num8;
										vector2 = (Vector2)num8;
										vector = (Vector2)num8;
										array2 = (Type[])num8;
										array4 = (Canvas[])(object)gameObject5;
										if (!flag52)
										{
											array21[0] = typeFromHandle7;
											Type typeFromHandle8 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
											bool flag53 = (object)typeFromHandle8 == null;
											num2 = unchecked((nint)null);
											graphic2 = (Graphic)(object)typeof(CanvasGroup);
											if (!flag53)
											{
												nint num16 = (nint)array21;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3575 @ rdx_v230 (Il2CppClass<System.Type[]>)+40]");
												num2 = 0;
												Canvas[] array24 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle8);
												bool flag54 = array24 == null;
												graphic2 = (Graphic)(object)typeFromHandle8;
												num14 = 0.33f;
												num9 = num8;
												vector2 = (Vector2)num8;
												vector = (Vector2)num8;
												array2 = (Type[])num8;
												array4 = (Canvas[])(object)gameObject5;
												Type type6 = typeFromHandle8;
												if (flag54)
												{
													Canvas[] array25 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type6);
													throw array25;
												}
											}
											bool flag55 = array21.Length <= 1;
											num14 = 0.33f;
											num9 = num8;
											vector2 = (Vector2)num8;
											vector = (Vector2)num8;
											array2 = (Type[])num8;
											array4 = (Canvas[])(object)gameObject5;
											if (!flag55)
											{
												array21[1] = typeFromHandle8;
												GameObject gameObject6 = new GameObject("Chapter", array21);
												bool flag56 = (object)gameObject6 == null;
												num14 = 0.33f;
												num9 = num8;
												vector2 = (Vector2)num8;
												vector = (Vector2)0;
												array3 = array21;
												num = unchecked((nint)"Chapter");
												graphic = (Graphic)(object)gameObject6;
												if (flag56)
												{
													break;
												}
												Transform transform7 = gameObject6.transform;
												bool flag57 = (object)transform7 == null;
												num14 = 0.33f;
												num9 = num8;
												vector2 = (Vector2)num8;
												vector = (Vector2)0;
												array3 = array21;
												num = (nint)typeof(RectTransform);
												graphic = (Graphic)(object)gameObject6;
												if (flag57)
												{
													break;
												}
												bool flag58 = (object)transform7.GetType() != typeof(RectTransform);
												Transform transform8 = null;
												if (!flag58)
												{
													transform8 = transform7;
												}
												bool flag59 = (object)transform8 == null;
												num14 = 0.33f;
												num9 = num8;
												vector2 = (Vector2)num8;
												vector = (Vector2)0;
												array3 = array21;
												num7 = (nint)typeof(RectTransform);
												if (flag59)
												{
													goto IL_3016;
												}
												transform8.SetParent(transform4, worldPositionStays: false);
												Stretch((RectTransform)transform8, (Vector2)num8, (Vector2)num8);
												CanvasGroup canvasGroup2 = (chapterGroup = gameObject6.GetComponent<CanvasGroup>());
												array4 = (Canvas[])(object)chapterGroup;
												bool flag60 = (object)chapterGroup == null;
												num14 = 0.33f;
												num9 = num8;
												vector2 = (Vector2)num8;
												vector = (Vector2)0;
												array3 = (Type[])num8;
												num = (nint)canvasGroup2;
												graphic = (Graphic)(object)chapterGroup;
												if (flag60)
												{
													break;
												}
												chapterGroup.blocksRaycasts = false;
												chapterGroup.interactable = false;
												_ = chapterColor;
												Text text3 = NewText("Label", transform8, (Vector2)num8, vector3, size, color2, alignment);
												chapterLabel = text3;
												_ = chapterColor;
												Image image = (chapterLine = NewImage("ChapterLine", transform4, (Vector2)num8, (Vector2)num8, (Color)vector3));
												graphic = chapterLine;
												bool flag61 = (object)chapterLine == null;
												num14 = 0.585f;
												num9 = num8;
												vector2 = (Vector2)num8;
												vector = (Vector2)num8;
												array3 = (Type[])num8;
												num = (nint)image;
												if (flag61)
												{
													break;
												}
												RectTransform rectTransform3 = chapterLine.rectTransform;
												bool flag62 = (object)rectTransform3 == null;
												num14 = 0.585f;
												num9 = 3f;
												vector2 = (Vector2)num8;
												vector = (Vector2)num8;
												array3 = (Type[])num8;
												num = unchecked((nint)null);
												if (flag62)
												{
													break;
												}
												rectTransform3.sizeDelta = (Vector2)num8;
												bool flag63 = (object)chapterLine == null;
												num14 = 0.585f;
												num9 = 3f;
												vector2 = (Vector2)num8;
												vector = (Vector2)num8;
												array3 = null;
												num = (nint)num8;
												graphic = chapterLine;
												if (flag63)
												{
													break;
												}
												GameObject gameObject7 = chapterLine.gameObject;
												bool flag64 = (object)gameObject7 == null;
												num14 = 0.585f;
												num9 = 3f;
												vector2 = (Vector2)num8;
												vector = (Vector2)num8;
												array3 = null;
												num = unchecked((nint)null);
												graphic = chapterLine;
												if (flag64)
												{
													break;
												}
												gameObject7.SetActive(value: false);
												_ = textColor;
												Text text4 = NewText("Title", transform8, (Vector2)num8, vector3, size, color2, alignment);
												chapterName = text4;
												gameObject6.SetActive(value: false);
												Type[] array26 = new Type[2];
												Type typeFromHandle9 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
												bool flag65 = array26 == null;
												num14 = 0.42f;
												num9 = num8;
												vector2 = (Vector2)num8;
												vector = (Vector2)num8;
												array3 = null;
												num = unchecked((nint)null);
												graphic = (Graphic)(object)typeof(RectTransform);
												if (flag65)
												{
													break;
												}
												bool flag66 = (object)typeFromHandle9 == null;
												num2 = unchecked((nint)null);
												graphic2 = (Graphic)(object)typeof(RectTransform);
												if (!flag66)
												{
													nint num17 = (nint)array26;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3734 @ rdx_v228 (Il2CppClass<System.Type[]>)+40]");
													num2 = 0;
													Canvas[] array27 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle9);
													bool flag67 = array27 == null;
													graphic2 = (Graphic)(object)typeFromHandle9;
													num14 = 0.42f;
													num9 = num8;
													vector2 = (Vector2)num8;
													vector = (Vector2)num8;
													array2 = null;
													Type type7 = typeFromHandle9;
													if (flag67)
													{
														Canvas[] array28 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type7);
														throw array28;
													}
												}
												bool flag68 = array26.Length <= 0;
												num14 = 0.42f;
												num9 = num8;
												vector2 = (Vector2)num8;
												vector = (Vector2)num8;
												array2 = null;
												if (!flag68)
												{
													array26[0] = typeFromHandle9;
													Type typeFromHandle10 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
													bool flag69 = (object)typeFromHandle10 == null;
													num2 = unchecked((nint)null);
													graphic2 = (Graphic)(object)typeof(CanvasGroup);
													if (!flag69)
													{
														nint num18 = (nint)array26;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3762 @ rdx_v226 (Il2CppClass<System.Type[]>)+40]");
														num2 = 0;
														Canvas[] array29 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle10);
														bool flag70 = array29 == null;
														graphic2 = (Graphic)(object)typeFromHandle10;
														num14 = 0.42f;
														num9 = num8;
														vector2 = (Vector2)num8;
														vector = (Vector2)num8;
														array2 = null;
														Type type8 = typeFromHandle10;
														if (flag70)
														{
															Canvas[] array30 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type8);
															throw array30;
														}
													}
													bool flag71 = array26.Length <= 1;
													num14 = 0.42f;
													num9 = num8;
													vector2 = (Vector2)num8;
													vector = (Vector2)num8;
													array2 = null;
													if (!flag71)
													{
														array26[1] = typeFromHandle10;
														GameObject gameObject8 = new GameObject("Slide", array26);
														bool flag72 = (object)gameObject8 == null;
														num14 = 0.42f;
														num9 = num8;
														vector2 = (Vector2)num8;
														vector = (Vector2)0;
														array3 = array26;
														num = unchecked((nint)"Slide");
														graphic = (Graphic)(object)gameObject8;
														if (flag72)
														{
															break;
														}
														Transform transform9 = gameObject8.transform;
														bool flag73 = (object)transform9 == null;
														num14 = 0.42f;
														num9 = num8;
														vector2 = (Vector2)num8;
														vector = (Vector2)0;
														array3 = array26;
														num = (nint)typeof(RectTransform);
														graphic = (Graphic)(object)gameObject8;
														if (flag73)
														{
															break;
														}
														bool flag74 = (object)transform9.GetType() != typeof(RectTransform);
														transform10 = null;
														if (!flag74)
														{
															transform10 = transform9;
														}
														bool flag75 = (object)transform10 == null;
														num14 = 0.42f;
														num9 = num8;
														vector2 = (Vector2)num8;
														vector = (Vector2)0;
														array3 = array26;
														num7 = (nint)typeof(RectTransform);
														if (flag75)
														{
															goto IL_3053;
														}
														transform10.SetParent(transform4, worldPositionStays: false);
														Stretch((RectTransform)transform10, (Vector2)num8, (Vector2)num8);
														CanvasGroup canvasGroup3 = (slideGroup = gameObject8.GetComponent<CanvasGroup>());
														bool flag76 = (object)slideGroup == null;
														num14 = 0.42f;
														num9 = num8;
														vector2 = (Vector2)num8;
														vector = (Vector2)0;
														array3 = (Type[])num8;
														num = (nint)canvasGroup3;
														graphic = (Graphic)(object)slideGroup;
														if (flag76)
														{
															break;
														}
														slideGroup.blocksRaycasts = true;
														slideGroup.interactable = true;
														Type[] array31 = new Type[1];
														Type typeFromHandle11 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
														bool flag77 = array31 == null;
														num14 = 0.42f;
														num9 = num8;
														vector2 = (Vector2)num8;
														vector = (Vector2)0;
														array3 = null;
														num = unchecked((nint)null);
														graphic = (Graphic)(object)typeof(RectTransform);
														if (flag77)
														{
															break;
														}
														bool flag78 = (object)typeFromHandle11 == null;
														num2 = unchecked((nint)null);
														graphic2 = (Graphic)(object)typeof(RectTransform);
														if (!flag78)
														{
															nint num19 = (nint)array31;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3860 @ rdx_v224 (Il2CppClass<System.Type[]>)+40]");
															num2 = 0;
															Canvas[] array32 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle11);
															bool flag79 = array32 == null;
															graphic2 = (Graphic)(object)typeFromHandle11;
															num14 = 0.42f;
															num9 = num8;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array2 = null;
															array4 = (Canvas[])(object)typeFromHandle11;
															Type type9 = typeFromHandle11;
															if (flag79)
															{
																Canvas[] array33 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type9);
																throw array33;
															}
														}
														bool flag80 = array31.Length <= 0;
														num14 = 0.42f;
														num9 = num8;
														vector2 = (Vector2)num8;
														vector = (Vector2)0;
														array2 = null;
														array4 = (Canvas[])(object)typeFromHandle11;
														if (!flag80)
														{
															array31[0] = typeFromHandle11;
															GameObject gameObject9 = new GameObject("CaptureArea", array31);
															bool flag81 = (object)gameObject9 == null;
															num14 = 0.42f;
															num9 = num8;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array3 = array31;
															num = unchecked((nint)"CaptureArea");
															graphic = (Graphic)(object)gameObject9;
															if (flag81)
															{
																break;
															}
															Transform transform11 = gameObject9.transform;
															bool flag82 = (object)transform11 == null;
															num14 = 0.42f;
															num9 = num8;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array3 = array31;
															num = (nint)typeof(RectTransform);
															graphic = (Graphic)(object)gameObject9;
															if (flag82)
															{
																break;
															}
															bool flag83 = (object)transform11.GetType() != typeof(RectTransform);
															Transform transform12 = null;
															if (!flag83)
															{
																transform12 = transform11;
															}
															bool flag84 = (object)transform12 == null;
															num14 = 0.42f;
															num9 = num8;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array3 = array31;
															num7 = (nint)typeof(RectTransform);
															if (flag84)
															{
																goto IL_3090;
															}
															transform12.SetParent(transform10, worldPositionStays: false);
															Stretch((RectTransform)transform12, (Vector2)num8, (Vector2)num8);
															_ = frameColor;
															Image image2 = NewImage("Frame", transform12, (Vector2)num8, (Vector2)num8, (Color)vector3);
															RoundedSprite.Apply(image2, 8f);
															bool flag85 = (object)image2 == null;
															num14 = 0.245f;
															num9 = 8f;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array3 = null;
															num = (nint)transform12;
															graphic = image2;
															if (flag85)
															{
																break;
															}
															GameObject gameObject10 = image2.gameObject;
															bool flag86 = (object)gameObject10 == null;
															num14 = 0.245f;
															num9 = 8f;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array3 = null;
															num = unchecked((nint)null);
															graphic = image2;
															if (flag86)
															{
																break;
															}
															AspectRatioFitter aspectRatioFitter = gameObject10.AddComponent<AspectRatioFitter>();
															bool flag87 = (object)aspectRatioFitter == null;
															num14 = 0.245f;
															num9 = 8f;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array3 = null;
															num = 0;
															graphic = (Graphic)(object)gameObject10;
															if (flag87)
															{
																break;
															}
															aspectRatioFitter.aspectMode = AspectRatioFitter.AspectMode.FitInParent;
															aspectRatioFitter.aspectRatio = 1.7777778f;
															Type[] array34 = new Type[3];
															Type typeFromHandle12 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
															bool flag88 = array34 == null;
															num14 = 0.245f;
															num9 = 1.7777778f;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array3 = null;
															num = unchecked((nint)null);
															graphic = (Graphic)(object)typeof(RectTransform);
															if (flag88)
															{
																break;
															}
															bool flag89 = (object)typeFromHandle12 == null;
															num2 = unchecked((nint)null);
															graphic2 = (Graphic)(object)typeof(RectTransform);
															if (!flag89)
															{
																nint num20 = (nint)array34;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v3977 @ rdx_v222 (Il2CppClass<System.Type[]>)+40]");
																num2 = 0;
																Canvas[] array35 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle12);
																bool flag90 = array35 == null;
																graphic2 = (Graphic)(object)typeFromHandle12;
																num14 = 0.245f;
																num9 = 1.7777778f;
																vector2 = (Vector2)num8;
																vector = (Vector2)0;
																array2 = null;
																array4 = (Canvas[])(object)image2;
																Type type10 = typeFromHandle12;
																if (flag90)
																{
																	Canvas[] array36 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type10);
																	throw array36;
																}
															}
															bool flag91 = array34.Length <= 0;
															num14 = 0.245f;
															num9 = 1.7777778f;
															vector2 = (Vector2)num8;
															vector = (Vector2)0;
															array2 = null;
															array4 = (Canvas[])(object)image2;
															if (!flag91)
															{
																array34[0] = typeFromHandle12;
																Type typeFromHandle13 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectMask2D));
																bool flag92 = (object)typeFromHandle13 == null;
																num2 = unchecked((nint)null);
																graphic2 = (Graphic)(object)typeof(RectMask2D);
																if (!flag92)
																{
																	nint num21 = (nint)array34;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4005 @ rdx_v220 (Il2CppClass<System.Type[]>)+40]");
																	num2 = 0;
																	Canvas[] array37 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle13);
																	bool flag93 = array37 == null;
																	graphic2 = (Graphic)(object)typeFromHandle13;
																	num14 = 0.245f;
																	num9 = 1.7777778f;
																	vector2 = (Vector2)num8;
																	vector = (Vector2)0;
																	array2 = null;
																	array4 = (Canvas[])(object)image2;
																	Type type11 = typeFromHandle13;
																	if (flag93)
																	{
																		Canvas[] array38 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type11);
																		throw array38;
																	}
																}
																bool flag94 = array34.Length <= 1;
																num14 = 0.245f;
																num9 = 1.7777778f;
																vector2 = (Vector2)num8;
																vector = (Vector2)0;
																array2 = null;
																array4 = (Canvas[])(object)image2;
																if (!flag94)
																{
																	array34[1] = typeFromHandle13;
																	Type typeFromHandle14 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
																	bool flag95 = (object)typeFromHandle14 == null;
																	num2 = unchecked((nint)null);
																	graphic2 = (Graphic)(object)typeof(Image);
																	if (!flag95)
																	{
																		nint num22 = (nint)array34;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4033 @ rdx_v218 (Il2CppClass<System.Type[]>)+40]");
																		num2 = 0;
																		Canvas[] array39 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle14);
																		bool flag96 = array39 == null;
																		graphic2 = (Graphic)(object)typeFromHandle14;
																		num14 = 0.245f;
																		num9 = 1.7777778f;
																		vector2 = (Vector2)num8;
																		vector = (Vector2)0;
																		array2 = null;
																		array4 = (Canvas[])(object)image2;
																		Type type12 = typeFromHandle14;
																		if (flag96)
																		{
																			Canvas[] array40 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)type12);
																			throw array40;
																		}
																	}
																	bool flag97 = array34.Length <= 2;
																	num14 = 0.245f;
																	num9 = 1.7777778f;
																	vector2 = (Vector2)num8;
																	vector = (Vector2)0;
																	array2 = null;
																	array4 = (Canvas[])(object)image2;
																	if (!flag97)
																	{
																		array34[2] = typeFromHandle14;
																		GameObject gameObject11 = new GameObject("View", array34);
																		bool flag98 = (object)gameObject11 == null;
																		num14 = 0.245f;
																		num9 = 1.7777778f;
																		vector2 = (Vector2)num8;
																		vector = (Vector2)0;
																		array3 = array34;
																		num = unchecked((nint)"View");
																		graphic = (Graphic)(object)gameObject11;
																		if (flag98)
																		{
																			break;
																		}
																		Transform transform13 = gameObject11.transform;
																		bool flag99 = (object)transform13 == null;
																		num14 = 0.245f;
																		num9 = 1.7777778f;
																		vector2 = (Vector2)num8;
																		vector = (Vector2)0;
																		array2 = array34;
																		array4 = (Canvas[])(object)image2;
																		if (!flag99)
																		{
																			bool flag100 = (object)transform13.GetType() != typeof(RectTransform);
																			transform14 = null;
																			if (!flag100)
																			{
																				transform14 = transform13;
																			}
																			bool flag101 = (object)transform14 == null;
																			num14 = 0.245f;
																			num9 = 1.7777778f;
																			vector2 = (Vector2)num8;
																			vector = (Vector2)0;
																			array3 = array34;
																			num7 = (nint)typeof(RectTransform);
																			if (!flag101)
																			{
																				RectTransform rectTransform4 = image2.rectTransform;
																				transform14.SetParent(rectTransform4, worldPositionStays: false);
																				Stretch((RectTransform)transform14, (Vector2)num8, (Vector2)num8);
																				((RectTransform)transform14).offsetMin = (Vector2)num8;
																				((RectTransform)transform14).offsetMax = (Vector2)num8;
																				Image component4 = gameObject11.GetComponent<Image>();
																				bool flag102 = (object)component4 == null;
																				num14 = 0.245f;
																				num9 = -4f;
																				vector2 = (Vector2)num8;
																				vector = (Vector2)0;
																				array3 = null;
																				num = 0;
																				graphic = (Graphic)(object)gameObject11;
																				if (flag102)
																				{
																					break;
																				}
																				nint num23 = (nint)component4;
																				Color color3 = (Color)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 89));
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AA0]");
																				vector2 = (Vector2)0;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AA0]");
																				_ = 0;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4133 @ r8_v76 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
																				vector = (Vector2)0;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4133 @ r8_v76 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
																				array3 = (Type[])0;
																				component4.color = color3;
																				array41 = (Canvas[])(object)new Type[1];
																				Type typeFromHandle15 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																				bool flag103 = array41 == null;
																				num14 = 0.245f;
																				num9 = -4f;
																				num = unchecked((nint)null);
																				graphic = (Graphic)(object)typeof(RectTransform);
																				if (flag103)
																				{
																					break;
																				}
																				bool flag104 = (object)typeFromHandle15 == null;
																				num2 = unchecked((nint)null);
																				graphic2 = (Graphic)(object)typeof(RectTransform);
																				if (!flag104)
																				{
																					nint num24 = (nint)array41;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4150 @ rdx_v216 (Il2CppClass<UnityEngine.Canvas[]>)+40]");
																					num2 = 0;
																					Canvas[] array42 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)typeFromHandle15);
																					bool flag105 = array42 == null;
																					graphic2 = (Graphic)(object)typeFromHandle15;
																					num14 = 0.245f;
																					num9 = -4f;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4150 @ rdx_v216 (Il2CppClass<UnityEngine.Canvas[]>)+40]");
																					num = 0;
																					graphic = (Graphic)(object)typeFromHandle15;
																					if (flag105)
																					{
																						Canvas[] array43 = UnityEngine.Object.FindObjectsByType<Canvas>((FindObjectsSortMode)graphic);
																						throw array43;
																					}
																				}
																				bool flag106 = array41.Length <= 0;
																				num14 = 0.245f;
																				num9 = -4f;
																				array2 = array3;
																				array4 = array41;
																				if (flag106)
																				{
																					goto IL_29e4;
																				}
																				array41[0] = (Canvas)(object)typeFromHandle15;
																				GameObject gameObject12 = new GameObject("Zoom", (Type[])(object)array41);
																				bool flag107 = (object)gameObject12 == null;
																				num14 = 0.245f;
																				num9 = -4f;
																				vector = (Vector2)0;
																				array3 = (Type[])(object)array41;
																				num = unchecked((nint)"Zoom");
																				graphic = (Graphic)(object)gameObject12;
																				if (flag107)
																				{
																					break;
																				}
																				Transform transform15 = gameObject12.transform;
																				if ((object)transform15 == null)
																				{
																					zoomRoot = null;
																					num = unchecked((nint)null);
																					goto IL_260e;
																				}
																				bool flag108 = (object)transform15.GetType() != typeof(RectTransform);
																				Transform transform16 = null;
																				if (!flag108)
																				{
																					transform16 = transform15;
																				}
																				bool flag109 = (object)transform16 == null;
																				num14 = 0.245f;
																				num9 = -4f;
																				vector = (Vector2)0;
																				array3 = (Type[])(object)array41;
																				num7 = (nint)typeof(RectTransform);
																				if (!flag109)
																				{
																					zoomRoot = (RectTransform)transform16;
																					bool flag110 = (object)transform15.GetType() != typeof(RectTransform);
																					num = unchecked((nint)null);
																					if (!flag110)
																					{
																						num = (nint)transform15;
																					}
																					bool flag111 = num == 0;
																					num14 = 0.245f;
																					num9 = -4f;
																					vector = (Vector2)0;
																					array3 = (Type[])(object)array41;
																					nint num25 = (nint)typeof(RectTransform);
																					if (!flag111)
																					{
																						goto IL_260e;
																					}
																					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																					num7 = num25;
																				}
																				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																			}
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																			goto IL_3090;
																		}
																		RectTransform rectTransform5 = ((Graphic)(object)array4).rectTransform;
																		array3 = array2;
																		num = unchecked((nint)null);
																		graphic = (Graphic)(object)array4;
																		break;
																	}
																}
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
				goto IL_29e4;
				IL_023f:
				transform = (Transform)(transform + 1);
				transform2 = transform;
				continue;
				IL_2f87:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				goto IL_2f12;
				IL_260e:
				bool flag112 = (object)zoomRoot == null;
				num14 = 0.245f;
				num9 = -4f;
				vector = (Vector2)0;
				array3 = (Type[])(object)array41;
				graphic = (Graphic)(object)zoomRoot;
				if (flag112)
				{
					break;
				}
				zoomRoot.SetParent(transform14, worldPositionStays: false);
				Stretch(zoomRoot, (Vector2)num8, (Vector2)num8);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
				_ = 0;
				Image image3 = NewImage("Capture", zoomRoot, (Vector2)num8, (Vector2)num8, (Color)vector3);
				slideImage = image3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
				_ = 0;
				Image image4 = (slideImageNext = NewImage("CaptureNext", zoomRoot, (Vector2)num8, (Vector2)num8, (Color)vector3));
				bool flag113 = (object)slideImageNext == null;
				num14 = 0.245f;
				num9 = num8;
				vector2 = (Vector2)num8;
				vector = (Vector2)num8;
				array3 = (Type[])num8;
				num = (nint)image4;
				graphic = slideImageNext;
				if (flag113)
				{
					break;
				}
				GameObject gameObject13 = slideImageNext.gameObject;
				bool flag114 = (object)gameObject13 == null;
				num14 = 0.245f;
				num9 = num8;
				vector2 = (Vector2)num8;
				vector = (Vector2)num8;
				array3 = (Type[])num8;
				num = unchecked((nint)null);
				graphic = slideImageNext;
				if (flag114)
				{
					break;
				}
				gameObject13.SetActive(value: false);
				_ = sColor;
				Image image5 = (slideAccent = NewImage("Accent", transform10, (Vector2)num8, (Vector2)num8, (Color)vector3));
				graphic = slideAccent;
				bool flag115 = (object)slideAccent == null;
				num14 = 0.165f;
				num9 = num8;
				vector2 = (Vector2)num8;
				vector = (Vector2)num8;
				array3 = (Type[])num8;
				num = (nint)image5;
				if (flag115)
				{
					break;
				}
				RectTransform rectTransform6 = slideAccent.rectTransform;
				bool flag116 = (object)rectTransform6 == null;
				num14 = 0.165f;
				num9 = num8;
				vector2 = (Vector2)num8;
				vector = (Vector2)num8;
				array3 = (Type[])num8;
				num = unchecked((nint)null);
				if (flag116)
				{
					break;
				}
				rectTransform6.pivot = (Vector2)num8;
				graphic = slideAccent;
				bool flag117 = (object)slideAccent == null;
				num14 = 0.165f;
				num9 = num8;
				vector2 = (Vector2)num8;
				vector = (Vector2)num8;
				array3 = null;
				num = (nint)num8;
				if (flag117)
				{
					break;
				}
				RectTransform rectTransform7 = slideAccent.rectTransform;
				bool flag118 = (object)rectTransform7 == null;
				num14 = 0.165f;
				num9 = num8;
				vector2 = (Vector2)num8;
				vector = (Vector2)num8;
				array3 = null;
				num = unchecked((nint)null);
				if (flag118)
				{
					break;
				}
				rectTransform7.sizeDelta = (Vector2)num8;
				_ = sColor;
				Text text5 = (slideTitle = NewText("Title", transform10, (Vector2)num8, vector3, size, color2, alignment));
				bool flag119 = (object)slideTitle == null;
				num14 = 0.165f;
				num9 = num8;
				vector2 = (Vector2)num8;
				vector = (Vector2)num8;
				array3 = (Type[])(object)transform10;
				num = (nint)text5;
				graphic = slideTitle;
				if (flag119)
				{
					break;
				}
				slideTitle.fontStyle = FontStyle.Bold;
				_ = textColor;
				Text text6 = NewText("Caption", transform10, (Vector2)num8, vector3, size, color2, alignment);
				slideCaption = text6;
				RectTransform rectTransform8 = NewRow("Dots", transform10, (Vector2)num8, (Vector2)num8, (float)vector3);
				dotRow = rectTransform8;
				_ = subTextColor;
				Text text7 = NewText("ClickHint", transform4, (Vector2)num8, vector3, size, color2, alignment);
				clickHint = text7;
				return;
				IL_3090:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				goto IL_3053;
				IL_2f12:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				return;
				IL_3053:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				goto IL_3016;
				IL_29e4:
				throw new IndexOutOfRangeException();
				IL_3016:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				goto IL_2f87;
			}
		}
		throw new NullReferenceException();
	}

	private static RectTransform NewRow(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, float spacing)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_010f: Expected VT, but got Obj
		//IL_013d: Expected I, but got Obj
		//IL_014d: Expected Obj, but got I
		//IL_01ee: Expected VT, but got Obj
		//IL_01f7: Expected VT, but got I4
		//IL_0207: Expected VT, but got Obj
		//IL_0239: Expected VT, but got Obj
		//IL_0242: Expected VT, but got I4
		//IL_0258: Expected VT, but got Obj
		//IL_0406: Expected VT, but got Obj
		//IL_040f: Expected VT, but got I4
		//IL_041d: Expected I, but got Obj
		//IL_02f7: Expected VT, but got I4
		//IL_02fd: Expected Obj, but got I
		//IL_0305: Expected VT, but got Obj
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Vector2 vector = anchorMin;
		Vector2 vector2 = anchorMax;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_037a;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v164 @ rdx_v28 (Il2CppClass<System.Type[]>)+40]");
			text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			bool flag2 = obj == null;
			vector = anchorMin;
			vector2 = anchorMax;
			runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
			if (flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				Type type = default;
				throw type;
			}
		}
		if (array.Length > 0)
		{
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(HorizontalLayoutGroup));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v330 @ rdx_v26 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				vector = anchorMin;
				vector2 = anchorMax;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj4 = default;
					throw obj4;
				}
			}
			if (array.Length > 1)
			{
				array[1] = typeFromHandle2;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				vector = (Vector2)array;
				vector2 = (Vector2)0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					vector = (Vector2)array;
					vector2 = (Vector2)0;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag6)
						{
							transform2 = transform;
						}
						bool flag7 = (object)transform2 == null;
						vector = (Vector2)array;
						vector2 = (Vector2)0;
						nint num3 = (nint)typeof(RectTransform);
						if (flag7)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							goto IL_03bf;
						}
						transform2.SetParent(parent, worldPositionStays: false);
						Stretch((RectTransform)transform2, anchorMin, anchorMax);
						HorizontalLayoutGroup component = gameObject.GetComponent<HorizontalLayoutGroup>();
						bool flag8 = (object)component == null;
						vector = anchorMax;
						vector2 = (Vector2)0;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag8)
						{
							float spacing2 = default;
							component.spacing = spacing2;
							component.childAlignment = TextAnchor.MiddleCenter;
							component.childControlHeight = true;
							component.childControlWidth = true;
							component.childForceExpandHeight = false;
							component.childForceExpandWidth = false;
							return (RectTransform)transform2;
						}
					}
				}
				goto IL_037a;
			}
		}
		goto IL_03bf;
		IL_037a:
		throw new NullReferenceException();
		IL_03bf:
		return (RectTransform)(object)new IndexOutOfRangeException();
	}

	private Text NewTextButton(Transform parent, string label, int size, Color normal, Color hover, Action onClick)
	{
		// ILSpy could not decompile this member: Error decompiling @06000110 DemoShowcase.NewTextButton: Index was outside the bounds of the array.
		// Please report the exception below,
		// along with the assembly it came from, at https://github.com/icsharpcode/ILSpy/issues/new
		// Error decompiling @06000110 DemoShowcase.NewTextButton
		// in assembly "Assembly-CSharp"
		//  ---> System.IndexOutOfRangeException: Index was outside the bounds of the array.
		//    at Internal.Runtime.CompilerHelpers.ThrowHelpers.ThrowIndexOutOfRangeException() in offset 5
		//    at ICSharpCode.Decompiler.Util.BitSet.get_Item(Int32 index) in BitSet.cs:line 65
		//    at ICSharpCode.Decompiler.IL.ILReader.ReadBlock(ImportedBlock block, CancellationToken cancellationToken) in ILReader.cs:line 567
		//    at ICSharpCode.Decompiler.IL.ILReader.ReadInstructions(CancellationToken cancellationToken) in ILReader.cs:line 506
		//    at ICSharpCode.Decompiler.IL.ILReader.ReadIL(MethodDefinitionHandle method, MethodBodyBlock body, GenericContext genericContext, ILFunctionKind kind, CancellationToken cancellationToken) in ILReader.cs:line 726
		//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.TransformDelegateConstruction(ILInstruction value, IMethod targetMethod, ILInstruction target, IType delegateType) in DelegateConstruction.cs:line 205
		//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.ICSharpCode.Decompiler.IL.Transforms.IILTransform.Run(ILFunction function, ILTransformContext context) in DelegateConstruction.cs:line 62
		//    at ICSharpCode.Decompiler.IL.ILFunction.RunTransforms(IEnumerable`1 transforms, ILTransformContext context) in ILFunction.cs:line 421
		//    at ICSharpCode.Decompiler.CSharp.CSharpDecompiler.DecompileBody(IMethod method, EntityDeclaration entityDecl, DecompileRun decompileRun, ITypeResolveContext decompilationContext, ExtensionInfo extensionInfo) in CSharpDecompiler.cs:line 2459
		// -- continuing with outer exception (ICSharpCode.Decompiler.DecompilerException) --
		// 
	}

	private unsafe Text NewText(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, int size, Color color, TextAnchor alignment)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_010f: Expected VT, but got Obj
		//IL_013d: Expected I, but got Obj
		//IL_014d: Expected Obj, but got I
		//IL_01f7: Expected VT, but got I4
		//IL_0207: Expected VT, but got Obj
		//IL_0242: Expected VT, but got I4
		//IL_0258: Expected VT, but got Obj
		//IL_0425: Expected VT, but got I4
		//IL_0433: Expected I, but got Obj
		//IL_02ee: Expected Obj, but got VT
		//IL_02f7: Expected VT, but got I4
		//IL_02fd: Expected Obj, but got I
		//IL_0305: Expected VT, but got Obj
		//IL_032d: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Transform transform = parent;
		Vector2 vector = anchorMin;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_0390;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v162 @ rdx_v31 (Il2CppClass<System.Type[]>)+40]");
			text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			bool flag2 = obj == null;
			transform = parent;
			vector = anchorMin;
			runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
			if (flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				Type type = default;
				throw type;
			}
		}
		if (array.Length > 0)
		{
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v329 @ rdx_v29 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				transform = parent;
				vector = anchorMin;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj4 = default;
					throw obj4;
				}
			}
			if (array.Length > 1)
			{
				array[1] = typeFromHandle2;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				transform = (Transform)(object)array;
				vector = (Vector2)0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform2 = gameObject.transform;
					bool flag5 = (object)transform2 == null;
					transform = (Transform)(object)array;
					vector = (Vector2)0;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform2.GetType() != typeof(RectTransform);
						Transform transform3 = null;
						if (!flag6)
						{
							transform3 = transform2;
						}
						bool flag7 = (object)transform3 == null;
						transform = (Transform)(object)array;
						vector = (Vector2)0;
						nint num3 = (nint)typeof(RectTransform);
						if (flag7)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							goto IL_03d5;
						}
						transform3.SetParent(parent, worldPositionStays: false);
						Vector2 vector2 = default;
						Stretch((RectTransform)transform3, anchorMin, vector2);
						Text component = gameObject.GetComponent<Text>();
						bool flag8 = (object)component == null;
						transform = (Transform)vector2;
						vector = (Vector2)0;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag8)
						{
							int fontSize = default;
							component.fontSize = fontSize;
							object obj5 = default;
							component.color = (Color)(&obj5);
							TextAnchor alignment2 = default;
							component.alignment = alignment2;
							component.supportRichText = true;
							component.horizontalOverflow = HorizontalWrapMode.Wrap;
							component.verticalOverflow = VerticalWrapMode.Overflow;
							component.raycastTarget = false;
							SetFont(component);
							return component;
						}
					}
				}
				goto IL_0390;
			}
		}
		goto IL_03d5;
		IL_0390:
		throw new NullReferenceException();
		IL_03d5:
		return (Text)(object)new IndexOutOfRangeException();
	}

	private unsafe static Image NewImage(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, Color color)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_010f: Expected VT, but got Obj
		//IL_013d: Expected I, but got Obj
		//IL_014d: Expected Obj, but got I
		//IL_01ee: Expected VT, but got Obj
		//IL_01f7: Expected VT, but got I4
		//IL_0207: Expected VT, but got Obj
		//IL_0239: Expected VT, but got Obj
		//IL_0242: Expected VT, but got I4
		//IL_0258: Expected VT, but got Obj
		//IL_03bf: Expected VT, but got Obj
		//IL_03c8: Expected VT, but got I4
		//IL_03d6: Expected I, but got Obj
		//IL_02f7: Expected VT, but got I4
		//IL_02fd: Expected Obj, but got I
		//IL_0305: Expected VT, but got Obj
		//IL_0320: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Vector2 vector = anchorMin;
		Vector2 vector2 = anchorMax;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_0333;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v162 @ rdx_v25 (Il2CppClass<System.Type[]>)+40]");
			text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			bool flag2 = obj == null;
			vector = anchorMin;
			vector2 = anchorMax;
			runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
			if (flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				Type type = default;
				throw type;
			}
		}
		if (array.Length > 0)
		{
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v329 @ rdx_v23 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				vector = anchorMin;
				vector2 = anchorMax;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj4 = default;
					throw obj4;
				}
			}
			if (array.Length > 1)
			{
				array[1] = typeFromHandle2;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				vector = (Vector2)array;
				vector2 = (Vector2)0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					vector = (Vector2)array;
					vector2 = (Vector2)0;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag6)
						{
							transform2 = transform;
						}
						bool flag7 = (object)transform2 == null;
						vector = (Vector2)array;
						vector2 = (Vector2)0;
						nint num3 = (nint)typeof(RectTransform);
						if (flag7)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							goto IL_0378;
						}
						transform2.SetParent(parent, worldPositionStays: false);
						Stretch((RectTransform)transform2, anchorMin, anchorMax);
						Image component = gameObject.GetComponent<Image>();
						bool flag8 = (object)component == null;
						vector = anchorMax;
						vector2 = (Vector2)0;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag8)
						{
							object obj5 = default;
							component.color = (Color)(&obj5);
							component.raycastTarget = false;
							return component;
						}
					}
				}
				goto IL_0333;
			}
		}
		goto IL_0378;
		IL_0333:
		throw new NullReferenceException();
		IL_0378:
		return (Image)(object)new IndexOutOfRangeException();
	}

	private void SetFont(Text text)
	{
		if (font == null)
		{
			Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			font = builtinResource;
		}
		text.font = font;
	}

	private static void Stretch(RectTransform rect, Vector2 anchorMin, Vector2 anchorMax)
	{
		rect.anchorMin = anchorMin;
		rect.anchorMax = anchorMax;
		Vector2 vector = default;
		rect.offsetMin = vector;
		rect.offsetMax = vector;
	}

	private unsafe static Color WithAlpha(Color color, float alpha)
	{
		//IL_0008: Expected native int or pointer, but got VT
		Color color2 = default;
		float r = default;
		((Color*)(nint)color2)->r = r;
		return color2;
	}

	public DemoShowcase()
	{
		//IL_09f1: Expected I4, but got I8
		List<Slide> list = new List<Slide>();
		Slide slide = new Slide();
		slide.titleKey = "ui.demo.s_normal.title";
		slide.captionKey = "ui.demo.s_normal.caption";
		int version = list._version + 1;
		list._version = version;
		Slide[] items = list._items;
		if (list._size >= items.Length)
		{
			((List<object>)(object)list).AddWithResize((object)slide);
		}
		else
		{
			int size = list._size + 1;
			list._size = size;
			int num = default;
			items[num] = slide;
		}
		Slide slide2 = new Slide
		{
			titleKey = "ui.demo.s1.title",
			captionKey = "ui.demo.s1.caption"
		};
		List<Shot> list2 = new List<Shot>();
		Shot shot = new Shot();
		Sprite[] images = new Sprite[5];
		shot.images = images;
		int version2 = list2._version + 1;
		list2._version = version2;
		Shot[] items2 = list2._items;
		if (list2._size >= items2.Length)
		{
			((List<object>)(object)list2).AddWithResize((object)shot);
		}
		else
		{
			int size2 = list2._size + 1;
			list2._size = size2;
			int num2 = default;
			items2[num2] = shot;
		}
		Shot shot2 = new Shot();
		Sprite[] images2 = new Sprite[5];
		shot2.images = images2;
		int version3 = list2._version + 1;
		list2._version = version3;
		Shot[] items3 = list2._items;
		if (list2._size >= items3.Length)
		{
			((List<object>)(object)list2).AddWithResize((object)shot2);
		}
		else
		{
			int size3 = list2._size + 1;
			list2._size = size3;
			int num3 = default;
			items3[num3] = shot2;
		}
		slide2.morePoses = list2;
		int version4 = list._version + 1;
		list._version = version4;
		Slide[] items4 = list._items;
		if (list._size >= items4.Length)
		{
			((List<object>)(object)list).AddWithResize((object)slide2);
		}
		else
		{
			int size4 = list._size + 1;
			list._size = size4;
			int num4 = default;
			items4[num4] = slide2;
		}
		sSlides = list;
		List<Slide> list3 = new List<Slide>();
		Slide slide3 = new Slide
		{
			titleKey = "ui.demo.m_normal.title",
			captionKey = "ui.demo.m_normal.caption"
		};
		int version5 = list3._version + 1;
		list3._version = version5;
		Slide[] items5 = list3._items;
		if (list3._size >= items5.Length)
		{
			((List<object>)(object)list3).AddWithResize((object)slide3);
		}
		else
		{
			int size5 = list3._size + 1;
			list3._size = size5;
			int num5 = default;
			items5[num5] = slide3;
		}
		Slide slide4 = new Slide
		{
			titleKey = "ui.demo.m1.title",
			captionKey = "ui.demo.m1.caption"
		};
		List<Shot> list4 = new List<Shot>();
		Shot shot3 = new Shot();
		Sprite[] images3 = new Sprite[5];
		shot3.images = images3;
		int version6 = list4._version + 1;
		list4._version = version6;
		Shot[] items6 = list4._items;
		if (list4._size >= items6.Length)
		{
			((List<object>)(object)list4).AddWithResize((object)shot3);
		}
		else
		{
			int size6 = list4._size + 1;
			list4._size = size6;
			int num6 = default;
			items6[num6] = shot3;
		}
		Shot shot4 = new Shot();
		Sprite[] images4 = new Sprite[5];
		shot4.images = images4;
		int version7 = list4._version + 1;
		list4._version = version7;
		Shot[] items7 = list4._items;
		if (list4._size >= items7.Length)
		{
			((List<object>)(object)list4).AddWithResize((object)shot4);
		}
		else
		{
			int size7 = list4._size + 1;
			list4._size = size7;
			int num7 = default;
			items7[num7] = shot4;
		}
		slide4.morePoses = list4;
		int version8 = list3._version + 1;
		list3._version = version8;
		Slide[] items8 = list3._items;
		if (list3._size >= items8.Length)
		{
			((List<object>)(object)list3).AddWithResize((object)slide4);
		}
		else
		{
			int size8 = list3._size + 1;
			list3._size = size8;
			int num8 = default;
			items8[num8] = slide4;
		}
		mSlides = list3;
		List<Link> list5 = new List<Link>();
		Link link = new Link
		{
			label = "Patreon",
			url = "https://www.patreon.com/c/WMGames/home"
		};
		int version9 = list5._version + 1;
		list5._version = version9;
		Link[] items9 = list5._items;
		if (list5._size >= items9.Length)
		{
			((List<object>)(object)list5).AddWithResize((object)link);
		}
		else
		{
			int size9 = list5._size + 1;
			list5._size = size9;
			int num9 = default;
			items9[num9] = link;
		}
		Link link2 = new Link
		{
			label = "Ci-en",
			url = "https://ci-en.dlsite.com/creator/16763"
		};
		int version10 = list5._version + 1;
		list5._version = version10;
		Link[] items10 = list5._items;
		if (list5._size >= items10.Length)
		{
			((List<object>)(object)list5).AddWithResize((object)link2);
		}
		else
		{
			int size10 = list5._size + 1;
			list5._size = size10;
			int num10 = default;
			items10[num10] = link2;
		}
		Link link3 = new Link
		{
			label = "X",
			url = "https://x.com/wrmy_"
		};
		int version11 = list5._version + 1;
		list5._version = version11;
		Link[] items11 = list5._items;
		if (list5._size >= items11.Length)
		{
			((List<object>)(object)list5).AddWithResize((object)link3);
		}
		else
		{
			int size11 = list5._size + 1;
			list5._size = size11;
			int num11 = default;
			items11[num11] = link3;
		}
		links = list5;
		titleSceneName = "Scenes/StartMenu";
		_ = 4278848270L;
		showOnLoadAfterChoice = true;
		fadeSeconds = 0.5f;
		poseSeconds = 3.5f;
		poseFadeSeconds = 0.8f;
		_ = 4289647336L;
		Color color = default;
		backgroundColor = color;
		_ = 4292405491L;
		frameColor = color;
		_ = 4288063929L;
		textColor = color;
		_ = 4284633841L;
		subTextColor = color;
		_ = 4291850295L;
		sColor = color;
		_ = 4285448934L;
		mColor = color;
		chapterHoldSeconds = 2.5f;
		chapterFadeSeconds = 0.8f;
		requestedShot = -1;
		chapterColor = color;
	}
}
