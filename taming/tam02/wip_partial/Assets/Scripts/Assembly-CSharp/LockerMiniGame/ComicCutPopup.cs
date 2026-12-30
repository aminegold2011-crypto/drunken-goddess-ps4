using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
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
				//IL_00ce: Expected I4, but got I8
				//IL_038a: Expected I4, but got Obj
				//IL_0098: Expected F4, but got I4
				//IL_01ca: Expected F4, but got I4
				ComicCutPopup comicCutPopup = _003C_003E4__this;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null || (object)comicCutPopup._group == null)
					{
						goto IL_037c;
					}
					comicCutPopup._group.blocksRaycasts = false;
					num = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_036e;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					bool flag = !(0.01f < time);
					float num2 = 0.01f;
					if (!flag)
					{
						num2 = time;
					}
					float num3 = unscaledDeltaTime / num2;
					num = num3 + _003Ct_003E5__2;
				}
				_003Ct_003E5__2 = num;
				Vector2 anchoredPosition = default;
				if (1f > num)
				{
					if (easeOut)
					{
					}
					if ((object)_003C_003E4__this != null && (object)comicCutPopup._rt != null)
					{
						comicCutPopup._rt.anchoredPosition = anchoredPosition;
						float num4 = _003Ct_003E5__2;
						if (!(0f > _003Ct_003E5__2))
						{
							if (num4 > 1f)
							{
								num4 = 1f;
							}
						}
						else
						{
							num4 = 0f;
						}
						if ((object)comicCutPopup._group != null)
						{
							float num5 = a1 - a0;
							float num6 = num5 * num4;
							float alpha = num6 + a0;
							comicCutPopup._group.alpha = alpha;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else if ((object)_003C_003E4__this != null && (object)comicCutPopup._rt != null)
				{
					comicCutPopup._rt.anchoredPosition = anchoredPosition;
					if ((object)comicCutPopup._group != null)
					{
						comicCutPopup._group.alpha = a1;
						if (comicCutPopup.IsShown)
						{
							goto IL_035f;
						}
						if ((object)comicCutPopup._rt != null)
						{
							comicCutPopup._rt.anchoredPosition = anchoredPosition;
							GameObject gameObject = _003C_003E4__this.gameObject;
							if ((object)gameObject != null)
							{
								gameObject.SetActive(value: false);
								goto IL_035f;
							}
						}
					}
				}
				goto IL_037c;
				IL_037c:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_036e:
				return false;
				IL_035f:
				comicCutPopup._anim = null;
				goto IL_036e;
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

		private Coroutine _anim;

		public bool IsShown { get; private set; }

		private void Init()
		{
			if (_ready)
			{
				return;
			}
			Transform transform = base.transform;
			Transform transform3;
			NullReferenceException ex;
			if ((object)transform == null)
			{
				_rt = null;
			}
			else
			{
				bool flag = (object)transform.GetType() != typeof(RectTransform);
				Transform transform2 = null;
				if (!flag)
				{
					transform2 = transform;
				}
				if ((object)transform2 == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
					transform3 = transform;
					goto IL_01b7;
				}
				_rt = (RectTransform)transform2;
				bool flag2 = (object)transform.GetType() != typeof(RectTransform);
				Transform transform4 = null;
				if (!flag2)
				{
					transform4 = transform;
				}
				bool flag3 = (object)transform4 == null;
				ex = (NullReferenceException)(object)transform;
				transform3 = (Transform)(object)typeof(RectTransform);
				if (flag3)
				{
					goto IL_01c7;
				}
			}
			CanvasGroup component = GetComponent<CanvasGroup>();
			_group = component;
			bool flag4 = (object)_rt == null;
			transform3 = _rt;
			if (!flag4)
			{
				Vector2 anchoredPosition = _rt.anchoredPosition;
				_rest = anchoredPosition;
				_ready = true;
				return;
			}
			goto IL_01b7;
			IL_01b7:
			ex = new NullReferenceException();
			goto IL_01c7;
			IL_01c7:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}

		public void Show()
		{
			Init();
			IsShown = true;
			GameObject gameObject = base.gameObject;
			gameObject.SetActive(value: true);
			Vector2 vector = default;
			float a = default;
			float time = default;
			bool easeOut = default;
			IEnumerator routine = Animate(vector, vector, 0f, a, time, easeOut);
			if (_anim != null)
			{
				StopCoroutine(_anim);
			}
			Coroutine anim = StartCoroutine(routine);
			_anim = anim;
		}

		public void Hide()
		{
			Init();
			if (!IsShown)
			{
				return;
			}
			IsShown = false;
			GameObject gameObject = base.gameObject;
			if (gameObject.activeInHierarchy)
			{
				Vector2 anchoredPosition = _rt.anchoredPosition;
				float alpha = _group.alpha;
				Vector2 to = default;
				float a = default;
				float time = default;
				bool easeOut = default;
				IEnumerator routine = Animate(anchoredPosition, to, alpha, a, time, easeOut);
				if (_anim != null)
				{
					StopCoroutine(_anim);
				}
				Coroutine anim = StartCoroutine(routine);
				_anim = anim;
			}
		}

		private void Run(IEnumerator routine)
		{
			if (_anim != null)
			{
				StopCoroutine(_anim);
			}
			Coroutine anim = StartCoroutine(routine);
			_anim = anim;
		}

		[IteratorStateMachine(typeof(_003CAnimate_003Ed__17))]
		private IEnumerator Animate(Vector2 from, Vector2 to, float a0, float a1, float time, bool easeOut)
		{
			_003CAnimate_003Ed__17 obj = new _003CAnimate_003Ed__17(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.from = from;
			obj.to = to;
			bool easeOut2 = default;
			obj.easeOut = easeOut2;
			obj.a0 = a0;
			float a2 = default;
			obj.a1 = a2;
			float time2 = default;
			obj.time = time2;
			return obj;
		}
	}
}
