using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class GambleRoulette : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CFade_003Ed__22 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public GambleRoulette _003C_003E4__this;

		public float from;

		public float to;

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
		public _003CFade_003Ed__22(int _003C_003E1__state)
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
			//IL_009a: Expected I4, but got I8
			//IL_0224: Expected I4, but got Obj
			//IL_016e: Expected F4, but got I4
			GambleRoulette gambleRoulette = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (!(gambleRoulette.group != null))
					{
						goto IL_0210;
					}
					_003Ct_003E5__2 = 0f;
					goto IL_00dd;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0210;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_00dd;
				}
			}
			goto IL_0216;
			IL_0216:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0210:
			return false;
			IL_00dd:
			if (gambleRoulette.fadeDuration > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / gambleRoulette.fadeDuration;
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
				if ((object)gambleRoulette.group != null)
				{
					float num3 = to - from;
					float num4 = num3 * num2;
					float alpha = num4 + from;
					gambleRoulette.group.alpha = alpha;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)gambleRoulette.group != null)
			{
				gambleRoulette.group.alpha = to;
				goto IL_0210;
			}
			goto IL_0216;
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
	private sealed class _003CRoll_003Ed__19 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public GambleRoulette _003C_003E4__this;

		public float percent;

		private float _003Ctarget_003E5__2;

		private float _003Cdistance_003E5__3;

		private float _003Ct_003E5__4;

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
		public _003CRoll_003Ed__19(int _003C_003E1__state)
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ rdx_v1+57D1EC+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v64 @ rcx_v3 (should have been resolved before IL gen)");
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

	[Header("Parts")]
	[SerializeField]
	private CanvasGroup group;

	[SerializeField]
	private Text titleText;

	[SerializeField]
	private Text chanceText;

	[SerializeField]
	private RectTransform successZone;

	[SerializeField]
	private Image successZoneImage;

	[SerializeField]
	private RectTransform needle;

	[SerializeField]
	private Text resultText;

	[Header("Timing")]
	[SerializeField]
	private float fadeDuration = 0.25f;

	[SerializeField]
	private float spinDuration = 2.8f;

	[Tooltip("How many times the needle sweeps across the bar before stopping")]
	[SerializeField]
	private int sweeps = 4;

	[SerializeField]
	private float resultHoldDuration = 1.1f;

	[Header("Colors")]
	[SerializeField]
	private Color successColor;

	[SerializeField]
	private Color failColor;

	private Color zoneBaseColor;

	public bool LastSuccess { get; private set; }

	private void Awake()
	{
		//IL_004c: Expected VT, but got F4
		if (successZoneImage != null)
		{
			zoneBaseColor = (Color)successZoneImage.color.r;
		}
	}

	[IteratorStateMachine(typeof(_003CRoll_003Ed__19))]
	public IEnumerator Roll(float percent)
	{
		_003CRoll_003Ed__19 obj = new _003CRoll_003Ed__19(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.percent = percent;
		return obj;
	}

	private static float PickStop(float zoneMin, float zoneMax, bool success)
	{
		//IL_003a: Expected F4, but got I4
		//IL_0163: Expected F4, but got I4
		//IL_01d5: Expected F4, but got I4
		if (!success)
		{
			float num = zoneMin - 0.02f;
			bool flag = !(0f < num);
			float num2 = 0f;
			if (!flag)
			{
				num2 = num;
			}
			float num3 = 1f - zoneMax;
			float num4 = num3 - 0.02f;
			bool flag2 = !(0f < num4);
			float num5 = 0f;
			if (!flag2)
			{
				num5 = num4;
			}
			float num6 = num5 + num2;
			bool flag3 = !(0f < num6);
			float num7 = 0f;
			if (!flag3)
			{
				float maxInclusive = num5 + num2;
				num7 = UnityEngine.Random.Range(0f, maxInclusive);
				if (!(num2 > num7))
				{
					float num8 = zoneMax + 0.02f;
					float num9 = num7 - num2;
					num7 = num9 + num8;
				}
			}
			return num7;
		}
		float num10 = zoneMax - zoneMin;
		float num11 = num10 * 0.25f;
		bool flag4 = !(0.02f > num11);
		float num12 = 0.02f;
		if (!flag4)
		{
			num12 = num11;
		}
		float maxInclusive2 = zoneMax - num12;
		float minInclusive = num12 + zoneMin;
		return UnityEngine.Random.Range(minInclusive, maxInclusive2);
	}

	private void SetNeedle(float x)
	{
		if (needle != null)
		{
			Vector2 vector = default;
			needle.anchorMin = vector;
			needle.anchorMax = vector;
			needle.anchoredPosition = vector;
		}
	}

	[IteratorStateMachine(typeof(_003CFade_003Ed__22))]
	private IEnumerator Fade(float from, float to)
	{
		_003CFade_003Ed__22 obj = new _003CFade_003Ed__22(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.from = from;
		obj.to = to;
		return obj;
	}

	private static void SetText(Text text, string value, Font font)
	{
		if (text != null)
		{
			text.text = value;
			if (font != null)
			{
				text.font = font;
			}
		}
	}

	public GambleRoulette()
	{
		Color color = default;
		successColor = color;
		failColor = color;
	}
}
