using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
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
			// HYPOTHESIS: lifted IL erases Mathf.Abs/Clamp01/Sign, the 0.04f press factor, the hoverScale multiplier and Color.Lerp targets; only fields hovering/pressing/k, dt*7, dt*18, k*k*(3-2k), Vector3.one, localScale and 2x Graphic.set_color survive in IL, so the tween formula below is inferred.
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
			// HYPOTHESIS: the original MoveNext body is lost in the recovered IL
			// (RVA 0x1b5a30 in the recovered Assembly-CSharp.dll, 118 B stub:
			// unmanaged memory load + unresolved indirect jump).
			// Recovered evidence driving this reconstruction:
			//   - fields: pages = List<(List<Slide> route, Color accent)>, <>7__wrap2 enumerator,
			//     shots = List<Sprite>; Dispose() disposes the enumerator; <>m__Finally1() resets
			//     state to -1 and disposes the enumerator (try/finally over foreach);
			//     the stub compares state <= 11 (12 switch targets 0..11 -> 11 yield sites).
			//   - DemoShowcase methods ShowCard/ShowSlide/ShowShots/Fade/WaitClick/ShowChapter/GoToTitle.
			//   - UIText keys ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click and
			//     ui.demo.click_title from the Taming Localization/UITexts table.
			// Call order, page order and the lock seconds below are inferred and remain HYPOTHESIS.
			DemoShowcase demoShowcase = _003C_003E4__this;
			if (demoShowcase == null)
			{
				throw new NullReferenceException();
			}
			switch (_003C_003E1__state)
			{
			case 0:
				_003C_003E1__state = -1;
				// HYPOTHESIS: Build() has no surviving call site in the recovered IL (its body is
				// intact at RVA 0x16084, 12,922 B, but the only lost bodies are PlayRoutine.MoveNext
				// and ShowChapter.MoveNext). Build() must run before the fields it creates are used,
				// otherwise state 0 throws NullReferenceException on slideGroup; we invoke it lazily here.
				if (demoShowcase.rootGroup == null)
				{
					demoShowcase.Build();
				}
				demoShowcase.IsPlaying = true;
				demoShowcase.slideGroup.gameObject.SetActive(value: false);
				demoShowcase.cardGroup.gameObject.SetActive(value: false);
				demoShowcase.chapterGroup.gameObject.SetActive(value: false);
				demoShowcase.rootGroup.alpha = 1f;
				_003Cpages_003E5__2 = new List<(List<Slide> route, Color accent)>();
				if (isS)
				{
					_003Cpages_003E5__2.Add((demoShowcase.sSlides, demoShowcase.sColor));
					_003Cpages_003E5__2.Add((demoShowcase.mSlides, demoShowcase.mColor));
				}
				else
				{
					_003Cpages_003E5__2.Add((demoShowcase.mSlides, demoShowcase.mColor));
					_003Cpages_003E5__2.Add((demoShowcase.sSlides, demoShowcase.sColor));
				}
				_003C_003E7__wrap2 = _003Cpages_003E5__2.GetEnumerator();
				if (showChapter)
				{
					_003C_003E2__current = demoShowcase.StartCoroutine(demoShowcase.ShowChapter());
					_003C_003E1__state = 1;
					return true;
				}
				goto case 1;
			case 1:
			{
				_003C_003E1__state = -1;
				List<Slide> firstRoute = ((_003Cpages_003E5__2.Count > 0) ? _003Cpages_003E5__2[0].route : null);
				string title = ((firstRoute != null && firstRoute.Count > 0) ? UIText.Get(firstRoute[0].titleKey) : "");
				string sub = ((firstRoute != null && firstRoute.Count > 0) ? UIText.Get(firstRoute[0].captionKey) : "");
				demoShowcase.ShowCard(title, sub, ending: false);
				demoShowcase.cardGroup.alpha = 0f;
				_003C_003E2__current = demoShowcase.Fade(demoShowcase.cardGroup, 1f, demoShowcase.fadeSeconds);
				_003C_003E1__state = 2;
				return true;
			}
			case 2:
				_003C_003E1__state = -1;
				_003C_003E2__current = demoShowcase.WaitClick("ui.demo.click", 0.8f);
				_003C_003E1__state = 3;
				return true;
			case 3:
				_003C_003E1__state = -1;
				_003C_003E2__current = demoShowcase.Fade(demoShowcase.cardGroup, 0f, demoShowcase.fadeSeconds);
				_003C_003E1__state = 4;
				return true;
			case 4:
			{
				_003C_003E1__state = -1;
				if (!_003C_003E7__wrap2.MoveNext())
				{
					_003C_003E7__wrap2.Dispose();
					demoShowcase.ShowCard(UIText.Get("ui.demo.end.title"), UIText.Get("ui.demo.end.sub"), ending: false);
					demoShowcase.cardGroup.alpha = 0f;
					_003C_003E2__current = demoShowcase.Fade(demoShowcase.cardGroup, 1f, demoShowcase.fadeSeconds);
					_003C_003E1__state = 8;
					return true;
				}
				(List<Slide> route, Color accent) page = _003C_003E7__wrap2.Current;
				List<Sprite> shots = new List<Sprite>();
				if (page.route != null)
				{
					for (int i = 0; i < page.route.Count; i++)
					{
						Slide slide = page.route[i];
						if (slide != null)
						{
							shots.AddRange(slide.GetImages());
						}
					}
				}
				_003Cshots_003E5__4 = shots;
				if (page.route != null && page.route.Count > 0)
				{
					demoShowcase.ShowSlide(page.route[0], page.accent, _003Cshots_003E5__4);
				}
				demoShowcase.slideGroup.alpha = 0f;
				_003C_003E2__current = demoShowcase.Fade(demoShowcase.slideGroup, 1f, demoShowcase.fadeSeconds);
				_003C_003E1__state = 5;
				return true;
			}
			case 5:
				_003C_003E1__state = -1;
				_003C_003E2__current = demoShowcase.ShowShots(_003Cshots_003E5__4);
				_003C_003E1__state = 6;
				return true;
			case 6:
				_003C_003E1__state = -1;
				_003C_003E2__current = demoShowcase.Fade(demoShowcase.slideGroup, 0f, demoShowcase.fadeSeconds);
				_003C_003E1__state = 7;
				return true;
			case 7:
				_003C_003E1__state = -1;
				goto case 4;
			case 8:
				_003C_003E1__state = -1;
				_003C_003E2__current = demoShowcase.WaitClick("ui.demo.click", 0.8f);
				_003C_003E1__state = 9;
				return true;
			case 9:
				_003C_003E1__state = -1;
				demoShowcase.ShowCard(UIText.Get("ui.demo.outro.title"), UIText.Get("ui.demo.outro.sub"), ending: true);
				_003C_003E2__current = demoShowcase.WaitClick("ui.demo.click_title", 0.8f, demoShowcase.linkRow);
				_003C_003E1__state = 10;
				return true;
			case 10:
				_003C_003E1__state = -1;
				_003C_003E2__current = demoShowcase.Fade(demoShowcase.rootGroup, 0f, demoShowcase.fadeSeconds);
				_003C_003E1__state = 11;
				return true;
			case 11:
				_003C_003E1__state = -1;
				demoShowcase.IsPlaying = false;
				demoShowcase.GoToTitle();
				return false;
			default:
				return false;
			}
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
			// HYPOTHESIS: the original MoveNext body is lost in the recovered IL
			// (RVA 0x1b5eb4, 106 B stub: unresolved indirect jump over a state table).
			// Recovered evidence:
			//   - fields: line (RectTransform), draw (Coroutine), shrink (Coroutine);
			//     stub compares state <= 8 (states 0..8 -> 8 yield sites); Dispose() is a bare ret.
			//   - DemoShowcase members used: chapterGroup, chapterLabel, chapterLine, chapterName,
			//     chapterHoldSeconds, chapterFadeSeconds, ScaleLine(RectTransform,float,float,float),
			//     Fade(CanvasGroup,float,float), HoldOrClick(float).
			//   - UIText keys ui.chapter.label ("Ch. {0}") and ui.chapter.1 exist in UITexts.
			// The exact order/timing (0.5 s draw, 0.35 s shrink) and chapter number 1 are inferred.
			DemoShowcase demoShowcase = _003C_003E4__this;
			if (demoShowcase == null)
			{
				throw new NullReferenceException();
			}
			switch (_003C_003E1__state)
			{
			case 0:
				_003C_003E1__state = -1;
				_003Cline_003E5__2 = demoShowcase.chapterLine.rectTransform;
				demoShowcase.chapterLabel.text = string.Format(UIText.Get("ui.chapter.label"), 1);
				demoShowcase.chapterLabel.color = demoShowcase.chapterColor;
				demoShowcase.SetFont(demoShowcase.chapterLabel);
				demoShowcase.chapterName.text = UIText.Get("ui.chapter.1");
				demoShowcase.chapterName.color = demoShowcase.textColor;
				demoShowcase.SetFont(demoShowcase.chapterName);
				demoShowcase.chapterGroup.gameObject.SetActive(value: true);
				demoShowcase.chapterLine.gameObject.SetActive(value: true);
				demoShowcase.chapterName.gameObject.SetActive(value: true);
				_003Cline_003E5__2.localScale = new Vector3(0f, 1f, 1f);
				demoShowcase.chapterGroup.alpha = 0f;
				_003C_003E2__current = demoShowcase.Fade(demoShowcase.chapterGroup, 1f, demoShowcase.chapterFadeSeconds);
				_003C_003E1__state = 1;
				return true;
			case 1:
				_003C_003E1__state = -1;
				_003Cdraw_003E5__3 = demoShowcase.StartCoroutine(ScaleLine(_003Cline_003E5__2, 0f, 1f, 0.5f));
				_003C_003E2__current = _003Cdraw_003E5__3;
				_003C_003E1__state = 2;
				return true;
			case 2:
				_003C_003E1__state = -1;
				_003C_003E2__current = HoldOrClick(demoShowcase.chapterHoldSeconds);
				_003C_003E1__state = 3;
				return true;
			case 3:
				_003C_003E1__state = -1;
				_003C_003E2__current = null;
				_003C_003E1__state = 4;
				return true;
			case 4:
				_003C_003E1__state = -1;
				_003Cshrink_003E5__4 = demoShowcase.StartCoroutine(ScaleLine(_003Cline_003E5__2, 1f, 0f, 0.35f));
				_003C_003E2__current = _003Cshrink_003E5__4;
				_003C_003E1__state = 5;
				return true;
			case 5:
				_003C_003E1__state = -1;
				_003C_003E2__current = demoShowcase.Fade(demoShowcase.chapterGroup, 0f, demoShowcase.chapterFadeSeconds);
				_003C_003E1__state = 6;
				return true;
			case 6:
				_003C_003E1__state = -1;
				_003C_003E2__current = null;
				_003C_003E1__state = 7;
				return true;
			case 7:
				_003C_003E1__state = -1;
				demoShowcase.chapterLine.gameObject.SetActive(value: false);
				demoShowcase.chapterName.gameObject.SetActive(value: false);
				demoShowcase.chapterGroup.gameObject.SetActive(value: false);
				_003C_003E2__current = null;
				_003C_003E1__state = 8;
				return true;
			case 8:
				_003C_003E1__state = -1;
				return false;
			default:
				return false;
			}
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
				// HYPOTHESIS: lifted IL reads an uninitialized Color local for this initial clickHint set_color; WithAlpha(textColor, 0f) inferred.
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
				// HYPOTHESIS: lifted IL reads a lost Color local for this pose crossfade; WithAlpha(Color.white, Clamp01(t/poseFadeSeconds)) inferred.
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
				// HYPOTHESIS: lifted IL reads an uninitialized Color local for this initial clickHint set_color; WithAlpha(textColor, 0f) inferred.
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
		// HYPOTHESIS: IL keeps t*3 but the Mathf.Sin result was lost (@1803B1560);
		// standard 0.5+0.5*sin pulse alpha is inferred (tam08 inference, not IL-proven).
		float wave = 0.5f + 0.5f * Mathf.Sin(t * 3f);
		return WithAlpha(textColor, wave);
	}

	private void SetDots(List<Sprite> shots, int index)
	{
		// HYPOTHESIS: lifted IL loop enumerators were corrupted; rebuilt as foreach over Transform and for over shots.Count.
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
			// HYPOTHESIS: normal/hover Color locals are uninitialized in lifted IL; mapped from textColor/subTextColor.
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
		// HYPOTHESIS: lifted IL link iteration loop was corrupted; rebuilt as foreach over links.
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
				// HYPOTHESIS: link button Color locals are uninitialized in lifted IL; mapped to textColor / Color.white.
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

	// Build() reconstruction from the recovered IL (RVA 0x16084, 12,922 B in the
	// recovered Assembly-CSharp.dll). What the IL still proves:
	//   - the runtime hierarchy object names, component types and creation order:
	//     DemoShowcase(RectTransform,Image,CanvasGroup) / Card(RectTransform,CanvasGroup) /
	//     Content(RectTransform) / Chapter(RectTransform,CanvasGroup) /
	//     Slide(RectTransform,CanvasGroup) / CaptureArea(RectTransform) /
	//     View(RectTransform,RectMask2D,Image) / Zoom(RectTransform);
	//     plus the helper-built Text/Image/row objects Title, Sub, Links, Label, ChapterLine,
	//     Frame, Capture, CaptureNext, Accent, Caption, Dots and ClickHint.
	//   - helper call counts: NewText x7, NewImage x5, NewRow x2, Stretch x8, SetParent x8,
	//     RoundedSprite.Apply(..., 8f) x1.
	//   - field stores: rootGroup, cardGroup, cardTitle, cardSub, linkRow, cardContent,
	//     chapterGroup, chapterLabel, chapterLine, chapterName, slideGroup, zoomRoot, slideImage,
	//     slideImageNext, slideAccent, slideTitle, slideCaption, dotRow, clickHint.
	//   - recovered constants/branches: FindObjectsByType<Canvas>(None) + isRootCanvas +
	//     scene-equality + GetComponent<CanvasScaler>() != null parent search; overrideSorting,
	//     sortingOrder 500; when no parent canvas exists: ScreenSpaceOverlay + CanvasScaler
	//     (ScaleWithScreenSize, referenceResolution height/width 1080, Expand) + GraphicRaycaster;
	//     AspectRatioFitter FitInParent (3), aspectRatio 1.7777778f; RoundedSprite.Apply radius 8f;
	//     View image color == backgroundColor (same lifted `this` offset 89 as the root image);
	//     View offsetMax uses -4f; chapterLine sizeDelta uses recovered 0.585f and 3f;
	//     FontStyle.Bold on the slide title.
	// HYPOTHESIS: the lifted pseudo-IL erased the stack arguments of every NewText/NewImage/
	// NewRow/Stretch call (replaced by uninitialized slot dummies), so all anchorMin/anchorMax,
	// font sizes, alignments, link/dot spacing and the Accent/capture-area geometry below are
	// inferred values chosen to match the recovered consumers (ShowCard offsetY 52, SetDots
	// 36x36 @ size 22, ShowCard link size 32, ShowSlide/ShowShots/ScaleLine, 16:9 captures) and
	// the reference 1080x1080 canvas. These layout numbers are NOT byte-exact and remain pending
	// a device screenshot comparison; the object graph, component types, colors, constants and
	// field bindings above are evidence-backed.
	private void Build()
	{
		Canvas parentCanvas = null;
		Canvas[] canvases = UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None);
		for (int i = 0; i < canvases.Length; i++)
		{
			Canvas candidate = canvases[i];
			if (candidate == null || !candidate.isRootCanvas)
			{
				continue;
			}
			GameObject candidateObject = candidate.gameObject;
			if (candidateObject == null || candidateObject.scene != base.gameObject.scene)
			{
				continue;
			}
			CanvasScaler candidateScaler = candidate.GetComponent<CanvasScaler>();
			if (candidateScaler == null)
			{
				continue;
			}
			parentCanvas = candidate;
			break;
		}

		// Root overlay canvas: full-screen dark backdrop, CanvasGroup used by PlayRoutine/Fade.
		GameObject rootObject = new GameObject("DemoShowcase", typeof(RectTransform), typeof(Image), typeof(CanvasGroup));
		RectTransform rootRect = (RectTransform)rootObject.transform;
		if (parentCanvas != null)
		{
			rootRect.SetParent(parentCanvas.transform, false);
		}
		Stretch(rootRect, Vector2.zero, Vector2.one);
		Image rootImage = rootObject.GetComponent<Image>();
		rootImage.color = backgroundColor;
		Canvas rootCanvas = rootObject.AddComponent<Canvas>();
		rootCanvas.overrideSorting = true;
		rootCanvas.sortingOrder = 500;
		if (parentCanvas == null)
		{
			rootCanvas.renderMode = RenderMode.ScreenSpaceOverlay;
			CanvasScaler rootScaler = rootObject.AddComponent<CanvasScaler>();
			rootScaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
			rootScaler.referenceResolution = new Vector2(1080f, 1080f);
			rootScaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
		}
		rootObject.AddComponent<GraphicRaycaster>();
		rootGroup = rootObject.GetComponent<CanvasGroup>();

		// Card page: title, sub text and (ending card only) the links row.
		GameObject cardObject = new GameObject("Card", typeof(RectTransform), typeof(CanvasGroup));
		RectTransform cardRect = (RectTransform)cardObject.transform;
		cardRect.SetParent(rootRect, false);
		Stretch(cardRect, Vector2.zero, Vector2.one);
		cardGroup = cardObject.GetComponent<CanvasGroup>();
		cardGroup.blocksRaycasts = false;
		cardGroup.interactable = false;

		GameObject contentObject = new GameObject("Content", typeof(RectTransform));
		cardContent = contentObject.GetComponent<RectTransform>();
		cardContent.SetParent(cardRect, false);
		Stretch(cardContent, Vector2.zero, Vector2.one);

		cardTitle = NewText("Title", cardContent, new Vector2(0.1f, 0.55f), new Vector2(0.9f, 0.72f), 52, textColor, TextAnchor.MiddleCenter);
		cardSub = NewText("Sub", cardContent, new Vector2(0.1f, 0.3f), new Vector2(0.9f, 0.55f), 28, subTextColor, TextAnchor.MiddleCenter);
		linkRow = NewRow("Links", cardContent, new Vector2(0.08f, 0.2f), new Vector2(0.92f, 0.28f), 33f);

		// Chapter card: label, gold line animated by ScaleLine, chapter name.
		GameObject chapterObject = new GameObject("Chapter", typeof(RectTransform), typeof(CanvasGroup));
		RectTransform chapterRect = (RectTransform)chapterObject.transform;
		chapterRect.SetParent(rootRect, false);
		Stretch(chapterRect, Vector2.zero, Vector2.one);
		chapterGroup = chapterObject.GetComponent<CanvasGroup>();
		chapterGroup.blocksRaycasts = false;
		chapterGroup.interactable = false;

		chapterLabel = NewText("Label", chapterRect, new Vector2(0.1f, 0.54f), new Vector2(0.9f, 0.62f), 30, chapterColor, TextAnchor.MiddleCenter);
		// HYPOTHESIS layout: the line stretches across the centre; sizeDelta uses the recovered
		// constants (0.585f, 3f) so the 3 px gold rule scales horizontally from localScale.x 0..1.
		chapterLine = NewImage("ChapterLine", rootRect, new Vector2(0.08f, 0.515f), new Vector2(0.92f, 0.515f), chapterColor);
		chapterLine.rectTransform.sizeDelta = new Vector2(0.585f, 3f);
		chapterLine.gameObject.SetActive(value: false);
		chapterName = NewText("Title", chapterRect, new Vector2(0.05f, 0.38f), new Vector2(0.95f, 0.51f), 56, textColor, TextAnchor.MiddleCenter);
		chapterObject.SetActive(value: false);

		// Slide page: framed 16:9 capture, clipped zoom view, accent bar, title/caption, dots.
		GameObject slideObject = new GameObject("Slide", typeof(RectTransform), typeof(CanvasGroup));
		RectTransform slideRect = (RectTransform)slideObject.transform;
		slideRect.SetParent(rootRect, false);
		Stretch(slideRect, Vector2.zero, Vector2.one);
		slideGroup = slideObject.GetComponent<CanvasGroup>();
		slideGroup.blocksRaycasts = true;
		slideGroup.interactable = true;

		GameObject captureAreaObject = new GameObject("CaptureArea", typeof(RectTransform));
		RectTransform captureAreaRect = (RectTransform)captureAreaObject.transform;
		captureAreaRect.SetParent(slideRect, false);
		Stretch(captureAreaRect, new Vector2(0.04f, 0.26f), new Vector2(0.96f, 0.96f));

		Image frameImage = NewImage("Frame", captureAreaRect, Vector2.zero, Vector2.one, frameColor);
		RoundedSprite.Apply(frameImage, 8f);
		AspectRatioFitter fitter = frameImage.gameObject.AddComponent<AspectRatioFitter>();
		fitter.aspectMode = AspectRatioFitter.AspectMode.FitInParent;
		fitter.aspectRatio = 1.7777778f;

		GameObject viewObject = new GameObject("View", typeof(RectTransform), typeof(RectMask2D), typeof(Image));
		RectTransform viewRect = (RectTransform)viewObject.transform;
		viewRect.SetParent(frameImage.rectTransform, false);
		Stretch(viewRect, Vector2.zero, Vector2.one);
		viewRect.offsetMin = new Vector2(4f, 4f);
		viewRect.offsetMax = new Vector2(-4f, -4f);
		Image viewImage = viewObject.GetComponent<Image>();
		viewImage.color = backgroundColor;

		GameObject zoomObject = new GameObject("Zoom", typeof(RectTransform));
		zoomRoot = (RectTransform)zoomObject.transform;
		zoomRoot.SetParent(viewRect, false);
		Stretch(zoomRoot, Vector2.zero, Vector2.one);

		// HYPOTHESIS: the recovered IL shows two stacked capture Images with the second one
		// initially inactive; their constructor color argument was lost, Color.white matches
		// ShowSlide's reset of slideImage.color.
		slideImage = NewImage("Capture", zoomRoot, Vector2.zero, Vector2.one, Color.white);
		slideImageNext = NewImage("CaptureNext", zoomRoot, Vector2.zero, Vector2.one, Color.white);
		slideImageNext.gameObject.SetActive(value: false);

		// HYPOTHESIS layout: small vertical accent bar left of the slide title; the lifted IL
		// only proves that pivot and sizeDelta are assigned on its RectTransform (0.165f gadget).
		slideAccent = NewImage("Accent", slideRect, new Vector2(0.06f, 0.19f), new Vector2(0.06f, 0.25f), sColor);
		slideAccent.rectTransform.pivot = new Vector2(0f, 0.5f);
		slideAccent.rectTransform.sizeDelta = new Vector2(6f, 36f);

		slideTitle = NewText("Title", slideRect, new Vector2(0.09f, 0.19f), new Vector2(0.91f, 0.25f), 40, sColor, TextAnchor.MiddleLeft);
		slideTitle.fontStyle = FontStyle.Bold;
		slideCaption = NewText("Caption", slideRect, new Vector2(0.09f, 0.13f), new Vector2(0.91f, 0.19f), 26, textColor, TextAnchor.MiddleLeft);
		dotRow = NewRow("Dots", slideRect, new Vector2(0.1f, 0.07f), new Vector2(0.9f, 0.12f), 12f);

		// Shared click hint is owned by the root so both card and slide pages can show it.
		clickHint = NewText("ClickHint", rootRect, new Vector2(0.1f, 0.025f), new Vector2(0.9f, 0.08f), 22, subTextColor, TextAnchor.MiddleCenter);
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
