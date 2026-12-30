using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;

namespace LockerMiniGame
{
	[RequireComponent(typeof(CanvasGroup))]
	public class ComicCutPopup : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CAnimate_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ComicCutPopup _003C_003E4__this;

			public bool easeOut;

			public Vector2 from;

			public Vector2 to;

			public float a0;

			public float a1;

			public float time;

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
			public _003CAnimate_003Ed__17(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				ComicCutPopup comicCutPopup = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null || (object)comicCutPopup._group == null)
					{
						throw new NullReferenceException();
					}
					comicCutPopup._group.blocksRaycasts = false;
					_003Ct_003E5__2 = 0f;
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					float num2 = 0.01f;
					if (0.01f < time)
					{
						num2 = time;
					}
					_003Ct_003E5__2 += Time.unscaledDeltaTime / num2;
				}
				else
				{
					return false;
				}
				float num = _003Ct_003E5__2;
				if (1f > num)
				{
					float num4 = num;
					if (0f > num4)
					{
						num4 = 0f;
					}
					else if (num4 > 1f)
					{
						num4 = 1f;
					}
					if (easeOut)
					{
						num4 = 1f - (1f - num4) * (1f - num4);
					}
					if ((object)_003C_003E4__this != null && (object)comicCutPopup._rt != null)
					{
						comicCutPopup._rt.anchoredPosition = Vector2.LerpUnclamped(from, to, num4);
						if ((object)comicCutPopup._group != null)
						{
							comicCutPopup._group.alpha = a0 + (a1 - a0) * num4;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
					throw new NullReferenceException();
				}
				if ((object)_003C_003E4__this != null && (object)comicCutPopup._rt != null)
				{
					comicCutPopup._rt.anchoredPosition = to;
					if ((object)comicCutPopup._group != null)
					{
						comicCutPopup._group.alpha = a1;
						if (!comicCutPopup.IsShown && (object)comicCutPopup._rt != null)
						{
							comicCutPopup._rt.anchoredPosition = to;
							GameObject gameObject = _003C_003E4__this.gameObject;
							if ((object)gameObject != null)
							{
								gameObject.SetActive(value: false);
							}
						}
						comicCutPopup._anim = null;
						return false;
					}
				}
				throw new NullReferenceException();
			}

			bool IEnumerator.MoveNext()
			{
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				throw new NotSupportedException();
			}
		}

		[Tooltip("Start this far left of the resting position when appearing")]
		public float enterOffset = 70f;

		[Tooltip("Move this far right while disappearing")]
		public float exitOffset = 70f;

		public float showTime = 0.35f;

		public float hideTime = 0.25f;

		private RectTransform _rt;

		private CanvasGroup _group;

		private Vector2 _rest;

		private bool _ready;

		public Coroutine _anim;

		public bool IsShown { get; set; }

		public void Init()
		{
			if (_ready)
			{
				return;
			}
			Transform transform = base.transform;
			_rt = transform as RectTransform;
			_group = GetComponent<CanvasGroup>();
			if ((object)_rt == null)
			{
				throw new NullReferenceException();
			}
			_rest = _rt.anchoredPosition;
			_ready = true;
		}

		public void Show()
		{
			Init();
			IsShown = true;
			base.gameObject.SetActive(value: true);
			Vector2 from = _rest + new Vector2(0f - enterOffset, 0f);
			IEnumerator routine = Animate(from, _rest, 0f, 1f, showTime, easeOut: true);
			if (_anim != null)
			{
				StopCoroutine(_anim);
			}
			_anim = StartCoroutine(routine);
		}

		public void Hide()
		{
			Init();
			if (!IsShown)
			{
				return;
			}
			IsShown = false;
			if (base.gameObject.activeInHierarchy)
			{
				Vector2 from = _rt.anchoredPosition;
				float a0 = _group.alpha;
				Vector2 to = _rest + new Vector2(exitOffset, 0f);
				IEnumerator routine = Animate(from, to, a0, 0f, hideTime, easeOut: true);
				if (_anim != null)
				{
					StopCoroutine(_anim);
				}
				_anim = StartCoroutine(routine);
			}
		}

		private void Run(IEnumerator routine)
		{
			if (_anim != null)
			{
				StopCoroutine(_anim);
			}
			_anim = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CAnimate_003Ed__17))]
		public IEnumerator Animate(Vector2 from, Vector2 to, float a0, float a1, float time, bool easeOut)
		{
			_003CAnimate_003Ed__17 obj = new _003CAnimate_003Ed__17(0);
			obj._003C_003E4__this = this;
			obj.from = from;
			obj.to = to;
			obj.easeOut = easeOut;
			obj.a0 = a0;
			obj.a1 = a1;
			obj.time = time;
			return obj;
		}
	}
}
