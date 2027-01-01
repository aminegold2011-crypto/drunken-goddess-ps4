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

		public List<Sprite> GetImages()
		{
			List<Sprite> list = new List<Sprite>();
			Sprite sprite = PickLanguage(images);
			if (sprite != null)
			{
				list.Add(sprite);
			}
			if (morePoses != null)
			{
				foreach (Shot morePose in morePoses)
				{
					if (morePose != null)
					{
						Sprite sprite2 = PickLanguage(morePose.images);
						if (sprite2 != null)
						{
							list.Add(sprite2);
						}
					}
				}
			}
			return list;
		}

		public Slide()
		{
			images = new Sprite[5];
			morePoses = new List<Shot>();
		}
	}

	[Serializable]
	public class Shot
	{
		public Sprite[] images;

		public Shot()
		{
			images = new Sprite[5];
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
			hoverScale = scale;
			fill = fillGraphic;
			fillNormal = normal;
			label = text;
			fillHover = hover;
			textNormal = textColorNormal;
			textHover = textColorHover;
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

		private void Update()
		{
			float num = ((!hovering) ? 0f : 1f);
			float unscaledDeltaTime = Time.unscaledDeltaTime;
			float num2 = unscaledDeltaTime * 7f;
			float num3 = Mathf.Abs(num - k);
			if (num3 > num2)
			{
				k += Mathf.Sign(num - k) * num2;
			}
			else
			{
				k = num;
			}
			float num4 = k * k * (3f - 2f * k);
			num4 = Mathf.Clamp01(num4);
			float num5 = Mathf.Clamp01(Time.unscaledDeltaTime * 18f);
			float scale = ((!pressing) ? 1f : (1f - 0.04f * num5));
			base.transform.localScale = Vector3.one * (1f + (hoverScale - 1f) * num4) * scale;
			if (fill != null)
			{
				fill.color = Color.Lerp(fillNormal, fillHover, num4);
			}
			if (label != null)
			{
				label.color = Color.Lerp(textNormal, textHover, num4);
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
			throw new NullReferenceException();
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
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
			throw new NotSupportedException();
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
		void IDisposable.Dispose()
		{
			_003C_003E7__wrap2.Dispose();
		}

		private bool MoveNext()
		{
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

		private void _003C_003Em__Finally1()
		{
			_003C_003E1__state = -1;
			_003C_003E7__wrap2.Dispose();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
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

		private bool MoveNext()
		{
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 = 0f;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					return false;
				}
				_003C_003E1__state = -1;
				_003Ct_003E5__2 += Time.unscaledDeltaTime;
			}
			if (seconds > _003Ct_003E5__2)
			{
				float num = Mathf.Clamp01(_003Ct_003E5__2 / seconds);
				float num2 = num * -2f;
				float num3 = num * 3f;
				float num4 = num2 * num;
				float num5 = num3 * num;
				float num6 = num4 * num;
				float num7 = num6 + num5;
				float num8 = 1f - num7;
				float num9 = Mathf.Clamp01(num8 * from + num7 * to);
				if (line == null)
				{
					throw new NullReferenceException();
				}
				line.localScale = new Vector3(num9, 1f, 1f);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			if (line == null)
			{
				throw new NullReferenceException();
			}
			line.localScale = new Vector3(to, 1f, 1f);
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
			throw new NotSupportedException();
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
			throw new NotSupportedException();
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

		private bool MoveNext()
		{
			DemoShowcase demoShowcase = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (demoShowcase == null || demoShowcase.clickHint == null || shots == null)
				{
					throw new NullReferenceException();
				}
				string text = UIText.Get("ui.demo.click");
				demoShowcase.clickHint.text = text;
				_003Cindex_003E5__2 = 0;
				_003Ctimer_003E5__4 = 0f;
				_003Clast_003E5__3 = shots.Count - 1;
				_003Cshown_003E5__5 = 0f;
				_003Ct_003E5__6 = 0f;
				demoShowcase.requestedShot = -1;
				demoShowcase.SetDots(shots, _003Cindex_003E5__2);
				if (demoShowcase.clickHint == null)
				{
					throw new NullReferenceException();
				}
				demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 2)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__6 += Time.unscaledDeltaTime;
				goto IL_FADE;
			}
			if (_003C_003E1__state != 1 && _003C_003E1__state != 3)
			{
				return false;
			}
			_003C_003E1__state = -1;
			_003Ctimer_003E5__4 += Time.unscaledDeltaTime;
			_003Cshown_003E5__5 += Time.unscaledDeltaTime;
			bool showHint = _003Cshown_003E5__5 >= 3f;
			if (demoShowcase == null)
			{
				throw new NullReferenceException();
			}
			if (showHint)
			{
				demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__5);
			}
			if (demoShowcase.clickHint == null)
			{
				throw new NullReferenceException();
			}
			if (showHint && ClickedOutside(demoShowcase.dotRow))
			{
				return false;
			}
			int nextShot;
			if (demoShowcase.requestedShot >= 0)
			{
				nextShot = demoShowcase.requestedShot;
				demoShowcase.requestedShot = -1;
			}
			else
			{
				if (_003Cindex_003E5__2 >= _003Clast_003E5__3 || _003Ctimer_003E5__4 < demoShowcase.poseSeconds)
				{
					goto IL_NEXT_FRAME;
				}
				nextShot = _003Cindex_003E5__2 + 1;
			}
			if (nextShot != _003Cindex_003E5__2)
			{
				_003Cindex_003E5__2 = nextShot;
				demoShowcase.SetDots(shots, nextShot);
				Sprite sprite = shots[_003Cindex_003E5__2];
				if (demoShowcase.slideImageNext == null)
				{
					throw new NullReferenceException();
				}
				demoShowcase.slideImageNext.sprite = sprite;
				GameObject nextObject = demoShowcase.slideImageNext.gameObject;
				if (nextObject == null)
				{
					throw new NullReferenceException();
				}
				nextObject.SetActive(value: true);
				_003Ct_003E5__6 = 0f;
				goto IL_FADE;
			}
		IL_NEXT_FRAME:
			_003C_003E2__current = null;
			_003C_003E1__state = 3;
			return true;
		IL_FADE:
			if (demoShowcase.poseFadeSeconds > _003Ct_003E5__6)
			{
				if (demoShowcase.slideImageNext == null)
				{
					throw new NullReferenceException();
				}
				demoShowcase.slideImageNext.color = WithAlpha(Color.white, Mathf.Clamp01(_003Ct_003E5__6 / demoShowcase.poseFadeSeconds));
				_003C_003E2__current = null;
				_003C_003E1__state = 2;
				return true;
			}
			Sprite currentSprite = shots[_003Cindex_003E5__2];
			if (demoShowcase.slideImage == null || demoShowcase.slideImageNext == null)
			{
				throw new NullReferenceException();
			}
			demoShowcase.slideImage.sprite = currentSprite;
			GameObject nextObject2 = demoShowcase.slideImageNext.gameObject;
			if (nextObject2 == null)
			{
				throw new NullReferenceException();
			}
			nextObject2.SetActive(value: false);
			_003Ctimer_003E5__4 = 0f;
			goto IL_NEXT_FRAME;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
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

		private bool MoveNext()
		{
			DemoShowcase demoShowcase = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (demoShowcase == null || demoShowcase.clickHint == null)
				{
					throw new NullReferenceException();
				}
				string text = UIText.Get(hintKey);
				demoShowcase.clickHint.text = text;
				demoShowcase.SetFont(demoShowcase.clickHint);
				demoShowcase.clickHint.color = WithAlpha(demoShowcase.textColor, 0f);
				_003Ct_003E5__3 = 0f;
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__3 += Time.unscaledDeltaTime;
			}
			else if (_003C_003E1__state == 2)
			{
				_003C_003E1__state = -1;
				goto IL_WAIT_CLICK;
			}
			else
			{
				return false;
			}
			if (lockSeconds > _003Ct_003E5__3)
			{
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			_003Cshown_003E5__2 = 0f;
		IL_WAIT_CLICK:
			if (ClickedOutside(except))
			{
				return false;
			}
			_003Cshown_003E5__2 += Time.unscaledDeltaTime;
			if (demoShowcase == null || demoShowcase.clickHint == null)
			{
				throw new NullReferenceException();
			}
			demoShowcase.clickHint.color = demoShowcase.Breathing(_003Cshown_003E5__2);
			_003C_003E2__current = null;
			_003C_003E1__state = 2;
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
			throw new NotSupportedException();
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
		if (images != null && images.Length != 0)
		{
			int[] order = new int[3];
			order[0] = UIText.Language;
			order[1] = 2;
			order[2] = 1;
			for (int i = 0; i < order.Length; i++)
			{
				int index = order[i];
				if (index >= 0 && index < images.Length && images[index] != null)
				{
					return images[index];
				}
			}
			for (int j = 0; j < images.Length; j++)
			{
				if (images[j] != null)
				{
					return images[j];
				}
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
			bool isS = playerData.smChoice == 1;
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
		if (!Input.GetKeyDown(KeyCode.Space) && !Input.GetKeyDown(KeyCode.Return))
		{
			if (!Input.GetMouseButtonDown(0))
			{
				return false;
			}
			if (except != null)
			{
				GameObject gameObject = except.gameObject;
				if (gameObject != null && gameObject.activeInHierarchy)
				{
					Canvas componentInParent = except.GetComponentInParent<Canvas>();
					if (componentInParent != null)
					{
						Canvas rootCanvas = componentInParent.rootCanvas;
						if (rootCanvas != null)
						{
							Camera cam = ((rootCanvas.renderMode == RenderMode.ScreenSpaceOverlay) ? null : rootCanvas.worldCamera);
							Vector3 mousePosition = Input.mousePosition;
							bool inside = RectTransformUtility.RectangleContainsScreenPoint(except, mousePosition, cam);
							return !inside;
						}
					}
				}
			}
		}
		return true;
	}

	private Color Breathing(float t)
	{
		// IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);
		// standard 0.5+0.5*sin pulse alpha is inferred and flagged in the report.
		float wave = 0.5f + 0.5f * Mathf.Sin(t * 3f);
		return WithAlpha(textColor, wave);
	}

	private void SetDots(List<Sprite> shots, int index)
	{
		foreach (Transform child in dotRow)
		{
			if (child == null)
			{
				throw new NullReferenceException();
			}
			GameObject childObject = child.gameObject;
			if (childObject == null)
			{
				throw new NullReferenceException();
			}
			childObject.SetActive(value: false);
			UnityEngine.Object.Destroy(child.gameObject);
		}
		dotRow.gameObject.SetActive(shots.Count > 1);
		for (int i = 0; i < shots.Count; i++)
		{
			int shot = i;
			Color normal = ((i == index) ? textColor : subTextColor);
			Color hover = textColor;
			Action onClick = delegate
			{
				requestedShot = shot;
			};
			Text text = NewTextButton(dotRow, "●", 22, normal, hover, onClick);
			GameObject dotObject = text.gameObject;
			LayoutElement layoutElement = dotObject.AddComponent<LayoutElement>();
			layoutElement.minHeight = 36f;
			layoutElement.minWidth = 36f;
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

	private void ShowCard(string title, string sub, bool ending)
	{
		slideGroup.gameObject.SetActive(value: false);
		cardGroup.gameObject.SetActive(value: true);
		cardTitle.text = title;
		cardSub.text = sub;
		SetFont(cardTitle);
		SetFont(cardSub);
		clickHint.gameObject.SetActive(value: true);
		dotRow.gameObject.SetActive(value: false);
		cardGroup.blocksRaycasts = ending;
		cardGroup.interactable = ending;
		float offsetY = (ending ? 52f : 0f);
		cardContent.anchoredPosition = new Vector2(0f, offsetY);
		foreach (Transform child in linkRow)
		{
			GameObject childObject = child.gameObject;
			if (childObject == null)
			{
				throw new NullReferenceException();
			}
			childObject.SetActive(value: false);
			UnityEngine.Object.Destroy(child.gameObject);
		}
		linkRow.gameObject.SetActive(ending);
		if (!ending)
		{
			return;
		}
		foreach (Link link in links)
		{
			if (link == null)
			{
				throw new NullReferenceException();
			}
			_003C_003Ec__DisplayClass64_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass64_0();
			CS_0024_003C_003E8__locals4.url = link.url;
			if (!string.IsNullOrEmpty(CS_0024_003C_003E8__locals4.url))
			{
				Action onClick = CS_0024_003C_003E8__locals4._003CShowCard_003Eb__0;
				NewTextButton(linkRow, link.label, 32, textColor, Color.white, onClick);
			}
		}
	}

	private void ShowSlide(Slide slide, Color accent, List<Sprite> shots)
	{
		cardGroup.gameObject.SetActive(value: false);
		slideGroup.gameObject.SetActive(value: true);
		clickHint.gameObject.SetActive(value: true);
		Sprite sprite = ((shots.Count > 0) ? shots[0] : null);
		slideImage.sprite = sprite;
		slideImage.color = Color.white;
		slideImageNext.gameObject.SetActive(value: false);
		zoomRoot.localScale = Vector3.one;
		slideAccent.color = accent;
		string title = UIText.Get(slide.titleKey);
		slideTitle.text = title;
		slideTitle.color = textColor;
		string caption = UIText.Get(slide.captionKey);
		slideCaption.text = caption;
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
								canvasScaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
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
		GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(HorizontalLayoutGroup));
		RectTransform rectTransform = (RectTransform)gameObject.transform;
		rectTransform.SetParent(parent, false);
		Stretch(rectTransform, anchorMin, anchorMax);
		HorizontalLayoutGroup component = gameObject.GetComponent<HorizontalLayoutGroup>();
		component.spacing = spacing;
		component.childAlignment = TextAnchor.MiddleCenter;
		component.childControlHeight = true;
		component.childControlWidth = true;
		component.childForceExpandHeight = false;
		component.childForceExpandWidth = false;
		return rectTransform;
	}

	private Text NewTextButton(Transform parent, string label, int size, Color normal, Color hover, Action onClick)
	{
		Text text = NewText("Button", parent, Vector2.zero, Vector2.zero, size, normal, TextAnchor.MiddleCenter);
		text.horizontalOverflow = HorizontalWrapMode.Overflow;
		text.raycastTarget = true;
		text.text = label;
		Button button = text.gameObject.AddComponent<Button>();
		button.transition = Selectable.Transition.None;
		button.onClick.AddListener(delegate
		{
			onClick();
		});
		ButtonFx buttonFx = text.gameObject.AddComponent<ButtonFx>();
		buttonFx.Setup(1.05f, null, default(Color), default(Color), text, normal, hover);
		return text;
	}

	private Text NewText(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, int size, Color color, TextAnchor alignment)
	{
		GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Text));
		RectTransform rectTransform = (RectTransform)gameObject.transform;
		rectTransform.SetParent(parent, false);
		Stretch(rectTransform, anchorMin, anchorMax);
		Text component = gameObject.GetComponent<Text>();
		component.fontSize = size;
		component.color = color;
		component.alignment = alignment;
		component.supportRichText = true;
		component.horizontalOverflow = HorizontalWrapMode.Wrap;
		component.verticalOverflow = VerticalWrapMode.Overflow;
		component.raycastTarget = false;
		SetFont(component);
		return component;
	}

	private static Image NewImage(string name, Transform parent, Vector2 anchorMin, Vector2 anchorMax, Color color)
	{
		GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Image));
		RectTransform rectTransform = (RectTransform)gameObject.transform;
		rectTransform.SetParent(parent, false);
		Stretch(rectTransform, anchorMin, anchorMax);
		Image component = gameObject.GetComponent<Image>();
		component.color = color;
		component.raycastTarget = false;
		return component;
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
		rect.offsetMin = Vector2.zero;
		rect.offsetMax = Vector2.zero;
	}

	private static Color WithAlpha(Color color, float alpha)
	{
		color.a = alpha;
		return color;
	}

	public DemoShowcase()
	{
		sSlides = new List<Slide>
		{
			new Slide
			{
				titleKey = "ui.demo.s_normal.title",
				captionKey = "ui.demo.s_normal.caption"
			},
			new Slide
			{
				titleKey = "ui.demo.s1.title",
				captionKey = "ui.demo.s1.caption",
				morePoses = new List<Shot>
				{
					new Shot
					{
						images = new Sprite[5]
					},
					new Shot
					{
						images = new Sprite[5]
					}
				}
			}
		};
		mSlides = new List<Slide>
		{
			new Slide
			{
				titleKey = "ui.demo.m_normal.title",
				captionKey = "ui.demo.m_normal.caption"
			},
			new Slide
			{
				titleKey = "ui.demo.m1.title",
				captionKey = "ui.demo.m1.caption",
				morePoses = new List<Shot>
				{
					new Shot
					{
						images = new Sprite[5]
					},
					new Shot
					{
						images = new Sprite[5]
					}
				}
			}
		};
		links = new List<Link>
		{
			new Link
			{
				label = "Patreon",
				url = "https://www.patreon.com/c/WMGames/home"
			},
			new Link
			{
				label = "Ci-en",
				url = "https://ci-en.dlsite.com/creator/16763"
			},
			new Link
			{
				label = "X",
				url = "https://x.com/wrmy_"
			}
		};
		titleSceneName = "Scenes/StartMenu";
		showOnLoadAfterChoice = true;
		fadeSeconds = 0.5f;
		poseSeconds = 3.5f;
		poseFadeSeconds = 0.8f;
		backgroundColor = new Color32(14, 11, 10, 255);
		frameColor = new Color32(232, 210, 174, 255);
		textColor = new Color32(243, 232, 216, 255);
		subTextColor = new Color32(185, 169, 150, 255);
		sColor = new Color32(241, 82, 98, 255);
		mColor = new Color32(55, 112, 208, 255);
		chapterHoldSeconds = 2.5f;
		chapterFadeSeconds = 0.8f;
		requestedShot = -1;
		chapterColor = new Color32(230, 194, 110, 255);
	}
}
