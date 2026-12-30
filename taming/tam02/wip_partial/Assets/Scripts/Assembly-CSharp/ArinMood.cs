using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class ArinMood : MonoBehaviour
{
	public enum Mood
	{
		None = 0,
		Tense = 1,
		Excited = 2,
		Languid = 3
	}

	[CompilerGenerated]
	private sealed class _003CPopupRoutine_003Ed__63 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RectTransform gauge;

		public float multiplier;

		public ArinMood _003C_003E4__this;

		public Color color;

		private Text _003Ctext_003E5__2;

		private RectTransform _003Crect_003E5__3;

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
		public _003CPopupRoutine_003Ed__63(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_036c: Expected I4, but got I8
			//IL_04f2: Expected I4, but got Obj
			//IL_043a: Expected VT, but got Ref
			//IL_01a8: Expected VT, but got Ref
			ArinMood arinMood = _003C_003E4__this;
			Color color2 = default;
			Vector2 vector = default;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string value = $"x{arg:0.#}";
				if ((object)arinMood != null)
				{
					Font currentFont = LanguageManager.GetCurrentFont();
					Color color = default;
					Font font = default;
					Text text = TooltipPanel.NewText("MoodPopup", gauge, value, arinMood.popupFontSize, color, font);
					_003Ctext_003E5__2 = text;
					if ((object)_003Ctext_003E5__2 != null)
					{
						_003Ctext_003E5__2.fontStyle = FontStyle.Bold;
						if ((object)_003Ctext_003E5__2 != null)
						{
							_003Ctext_003E5__2.alignment = TextAnchor.MiddleLeft;
							if ((object)_003Ctext_003E5__2 != null)
							{
								_003Ctext_003E5__2.horizontalOverflow = HorizontalWrapMode.Overflow;
								if ((object)_003Ctext_003E5__2 != null)
								{
									GameObject gameObject = _003Ctext_003E5__2.gameObject;
									if ((object)gameObject != null)
									{
										Outline outline = gameObject.AddComponent<Outline>();
										if ((object)outline != null)
										{
											outline.effectColor = (Color)(&color2);
											outline.effectDistance = vector;
											if ((object)_003Ctext_003E5__2 != null)
											{
												GameObject gameObject2 = _003Ctext_003E5__2.gameObject;
												if ((object)gameObject2 != null)
												{
													Canvas canvas = gameObject2.AddComponent<Canvas>();
													if ((object)canvas != null)
													{
														canvas.overrideSorting = true;
														canvas.sortingOrder = 80;
														if ((object)_003Ctext_003E5__2 != null)
														{
															RectTransform rectTransform = _003Ctext_003E5__2.rectTransform;
															_003Crect_003E5__3 = rectTransform;
															if ((object)_003Crect_003E5__3 != null)
															{
																_003Crect_003E5__3.anchorMax = vector;
																_003Crect_003E5__3.anchorMin = vector;
																if ((object)_003Crect_003E5__3 != null)
																{
																	_003Crect_003E5__3.pivot = vector;
																	if ((object)_003Crect_003E5__3 != null)
																	{
																		_003Crect_003E5__3.sizeDelta = vector;
																		_003Ct_003E5__4 = 0f;
																		goto IL_0395;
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
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__4;
				_003Ct_003E5__4 = num;
				goto IL_0395;
			}
			goto IL_04aa;
			IL_0395:
			if (arinMood.popupDuration > _003Ct_003E5__4 && _003Ctext_003E5__2 != null)
			{
				float num2 = _003Ct_003E5__4 / arinMood.popupDuration;
				_003Crect_003E5__3.anchoredPosition = vector;
				if (!(0.6f > num2))
				{
				}
				_003Ctext_003E5__2.color = (Color)(&color2);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003Ctext_003E5__2 != null)
			{
				GameObject gameObject3 = _003Ctext_003E5__2.gameObject;
				UnityEngine.Object.Destroy(gameObject3);
			}
			goto IL_04aa;
			IL_04aa:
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
	private sealed class _003CPunchRoutine_003Ed__61 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinMood _003C_003E4__this;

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
		public _003CPunchRoutine_003Ed__61(int _003C_003E1__state)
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
			//IL_007d: Expected I4, but got I8
			//IL_017a: Expected I4, but got Obj
			//IL_01aa: Expected I, but got Obj
			//IL_0149: Expected VT, but got Ref
			//IL_00ee: Expected VT, but got Ref
			ArinMood arinMood = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 = _003C_003E1__state;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					return false;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
			}
			Vector3 vector = default;
			if (0.45f > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / 0.45f;
				if ((object)_003C_003E4__this != null)
				{
					nint num3 = (nint)typeof(Vector3);
					float num4 = num2 * (float)Math.PI;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v262 @ rax_v14 (Il2CppClass<UnityEngine.Vector3>)+B8]");
					nint num5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
					if ((object)arinMood.badgeRect != null)
					{
						arinMood.badgeRect.localScale = (Vector3)(&vector);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)_003C_003E4__this != null && (object)arinMood.badgeRect != null)
			{
				arinMood.badgeRect.localScale = (Vector3)(&vector);
				arinMood.punchRoutine = null;
				return false;
			}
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

	[Header("Conditions")]
	[Tooltip("How many recent massage actions are summed (3 turns x 6)")]
	[SerializeField]
	private int window = 18;

	[Tooltip("Excited when the recent level sum is at least this")]
	[SerializeField]
	private int excitedMinSum = 60;

	[Tooltip("Languid when the recent level sum is at most this")]
	[SerializeField]
	private int languidMaxSum = 30;

	[Header("Effects (multiplier on relaxation / arousal gains)")]
	[Tooltip("x = relaxation gain multiplier, y = arousal gain multiplier")]
	[SerializeField]
	private Vector2 tenseMultiplier = (Vector2)1056964608;

	[Tooltip("x = relaxation gain multiplier, y = arousal gain multiplier")]
	[SerializeField]
	private Vector2 excitedMultiplier;

	[Tooltip("x = relaxation gain multiplier, y = arousal gain multiplier")]
	[SerializeField]
	private Vector2 languidMultiplier;

	[Header("Badge")]
	[Tooltip("RectTransform the badge sits in (right-aligned, vertically centered). Empty = left of the suspicion circle")]
	[SerializeField]
	private RectTransform anchor;

	[SerializeField]
	private float badgeHeight;

	[SerializeField]
	private int badgeFontSize;

	[Tooltip("Gap from the suspicion circle when the anchor is empty")]
	[SerializeField]
	private float autoAnchorGap;

	[SerializeField]
	private Color noneColor;

	[SerializeField]
	private Color tenseColor;

	[SerializeField]
	private Color excitedColor;

	[SerializeField]
	private Color languidColor;

	[Header("Panel (on hover)")]
	[SerializeField]
	private float panelWidth;

	[Tooltip("Panel pivot. (1,1) = panel's top-right sits at the offset point")]
	[SerializeField]
	private Vector2 panelPivot;

	[Tooltip("Panel position from the center of the badge anchor")]
	[SerializeField]
	private Vector2 panelOffset;

	[Tooltip("Optional. Empty RectTransform placed in the scene where the hover panel should appear (the panel's pivot sits on its center). Empty = Panel Offset from the badge")]
	[SerializeField]
	private RectTransform panelAnchor;

	[SerializeField]
	private int panelTitleFontSize;

	[SerializeField]
	private int panelFontSize;

	[SerializeField]
	private Color panelColor;

	[SerializeField]
	private Color panelBorderColor;

	[SerializeField]
	private Color panelTextColor;

	[SerializeField]
	private Color panelBulletColor;

	[Header("Gauge Popup")]
	[Tooltip("Where the 'x1.5' text pops up, from the right edge of the gauge")]
	[SerializeField]
	private Vector2 popupOffset;

	[SerializeField]
	private int popupFontSize;

	[SerializeField]
	private float popupRise;

	[SerializeField]
	private float popupDuration;

	private Mood shown;

	private bool started;

	private RectTransform badgeRect;

	private Image badgeImage;

	private Text badgeText;

	private RectTransform panelContent;

	private Coroutine punchRoutine;

	public static ArinMood Instance { get; private set; }

	private static MassageState State
	{
		get
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance != null)
			{
				return massageStateManager.State;
			}
			return (MassageState)(object)new NullReferenceException();
		}
	}

	private unsafe TooltipPanel.Style PanelStyle
	{
		get
		{
			//IL_005b: Expected native int or pointer, but got VT
			//IL_008e: Expected native int or pointer, but got VT
			//IL_009d: Expected native int or pointer, but got VT
			//IL_004d: Expected VT, but got I
			//IL_00d1: Expected native int or pointer, but got VT
			//IL_00e5: Expected native int or pointer, but got VT
			//IL_00f4: Expected native int or pointer, but got VT
			//IL_0103: Expected native int or pointer, but got VT
			//IL_0112: Expected native int or pointer, but got VT
			//IL_0121: Expected native int or pointer, but got VT
			//IL_0130: Expected native int or pointer, but got VT
			TooltipPanel.Style style = default;
			((TooltipPanel.Style*)(nint)style)->width = 0f;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			((TooltipPanel.Style*)(nint)style)->width = panelWidth;
			((TooltipPanel.Style*)(nint)style)->pivot = panelPivot;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rdx (ArinMood)+A4]");
			_ = 0;
			Vector2 offset;
			if (!(panelAnchor != null))
			{
				offset = panelOffset;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rdx (ArinMood)+AC]");
				Vector2 vector = (Vector2)0;
			}
			else
			{
				Vector2 vector2 = default;
				Vector2 vector = vector2;
				offset = vector2;
			}
			((TooltipPanel.Style*)(nint)style)->offset = offset;
			((TooltipPanel.Style*)(nint)style)->titleFontSize = panelTitleFontSize;
			((TooltipPanel.Style*)(nint)style)->fontSize = panelFontSize;
			((TooltipPanel.Style*)(nint)style)->color = panelColor;
			((TooltipPanel.Style*)(nint)style)->borderColor = panelBorderColor;
			((TooltipPanel.Style*)(nint)style)->textColor = panelTextColor;
			((TooltipPanel.Style*)(nint)style)->bulletColor = panelBulletColor;
			return style;
		}
	}

	private void Awake()
	{
		Instance = this;
		Action value = Refresh;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = Refresh;
		LanguageManager.OnLanguageChanged -= value;
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Start()
	{
		BuildBadge();
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		Mood mood = Get(massageStateManager.State);
		shown = mood;
		Refresh();
		started = true;
	}

	private void Update()
	{
		if (!started || !(MassageStateManager.Instance != null))
		{
			return;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		Mood mood = Get(massageStateManager.State);
		if (mood == shown)
		{
			return;
		}
		shown = mood;
		Refresh();
		if (badgeRect != null)
		{
			if (punchRoutine != null)
			{
				StopCoroutine(punchRoutine);
			}
			_003CPunchRoutine_003Ed__61 obj = new _003CPunchRoutine_003Ed__61(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
			punchRoutine = coroutine;
		}
		TipToast instance = TipToast.Instance;
		if ((object)instance != null)
		{
			string text = Key(mood);
			string key = "mood_toast_" + text;
			string text2 = LanguageManager.GetText(key);
			instance.ShowText(text2);
		}
		UnityEngine.Object.FindFirstObjectByType<BodyPoseController>()?.RefreshComfortIdle();
	}

	public static Mood Get(MassageState state)
	{
		//IL_0157: Expected I4, but got Obj
		if (state != null)
		{
			if (state.suspicion >= 3)
			{
				return Mood.Tense;
			}
			UnityEngine.Object obj = Instance;
			if (Instance != null)
			{
				List<int> recentLevels = state.recentLevels;
				if (state.recentLevels == null || (object)Instance == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (Mood)ex;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ rcx_v7 (System.Collections.Generic.List`1<System.Int32>)+18]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v53 @ rdi_v4 (UnityEngine.Object)+20]");
				if (num >= 0)
				{
					int num2 = Sum(state);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v53 @ rdi_v4 (UnityEngine.Object)+24]");
					if ((nint)num2 < (nint)0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v53 @ rdi_v4 (UnityEngine.Object)+28]");
						bool flag = (nint)num2 <= (nint)0;
						Mood result = Mood.Languid;
						if (!flag)
						{
							result = Mood.None;
						}
						return result;
					}
					return Mood.Excited;
				}
			}
		}
		return Mood.None;
	}

	private static int Sum(MassageState state)
	{
		//IL_0025: Unknown result type (might be due to invalid IL or missing references)
		//IL_002a: Expected I4, but got Unknown
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18103D1B0");
		int num = 0;
		List<int>.Enumerator enumerator = default;
		object obj = default;
		while (enumerator.MoveNext())
		{
			num += obj;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		return num;
	}

	public static string FaceName(Mood mood)
	{
		//IL_008e: Expected Obj, but got I4
		//IL_003c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0041: Expected Obj, but got Unknown
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F56]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		object obj = mood - 1;
		bool flag = mood == Mood.Tense;
		if (!flag)
		{
			object obj2 = obj - 1;
			if (!flag)
			{
				if ((nint)obj2 != 1)
				{
					return null;
				}
				return "Languid";
			}
			return "Excited";
		}
		return "Tense";
	}

	private unsafe static string Key(Mood mood)
	{
		//IL_002e: Expected Obj, but got Ref
		object obj = default;
		string text = ((Enum)(&obj)).ToString();
		if (text != null)
		{
			return text.ToLowerInvariant();
		}
		return (string)(object)new NullReferenceException();
	}

	public static Vector2 Multiplier(Mood mood)
	{
		//IL_0030: Expected Obj, but got I4
		//IL_0111: Expected VT, but got Obj
		//IL_0056: Unknown result type (might be due to invalid IL or missing references)
		//IL_005b: Expected Obj, but got Unknown
		Vector2 result2 = default;
		if (Instance != null)
		{
			object obj = mood - 1;
			bool flag = mood == Mood.Tense;
			if (!flag)
			{
				object obj2 = obj - 1;
				if (!flag)
				{
					if ((nint)obj2 != 1)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDEC0");
						Vector2 result = default;
						return result;
					}
					if ((object)Instance != null)
					{
						return result2;
					}
				}
				else if ((object)Instance != null)
				{
					return result2;
				}
			}
			else if ((object)Instance != null)
			{
				return result2;
			}
			NullReferenceException ex = new NullReferenceException();
			return (Vector2)ex;
		}
		return result2;
	}

	public void Record(int level)
	{
		//IL_004c: Expected Obj, but got I
		//IL_00a5: Expected Obj, but got I
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		List<int> recentLevels = massageState.recentLevels;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v92 @ rcx_v8 (System.Collections.Generic.List`1<System.Int32>)+1C]");
		_ = (nint)0 + (nint)1;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v92 @ rcx_v8 (System.Collections.Generic.List`1<System.Int32>)+10]");
		object obj = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v92 @ rcx_v8 (System.Collections.Generic.List`1<System.Int32>)+18]");
		nint num = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v80 @ r8_v3+18]");
		if (num >= 0)
		{
			recentLevels.AddWithResize(level);
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v92 @ rcx_v8 (System.Collections.Generic.List`1<System.Int32>)+18]");
			object obj2 = (nint)0 + (nint)1;
		}
		while (true)
		{
			MassageStateManager massageStateManager2 = MassageStateManager.Instance;
			MassageState massageState2 = massageStateManager2.State;
			List<int> recentLevels2 = massageState2.recentLevels;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ r8_v6 (System.Collections.Generic.List`1<System.Int32>)+18]");
			if ((nint)0 <= (nint)window)
			{
				break;
			}
			MassageStateManager massageStateManager3 = MassageStateManager.Instance;
			MassageState massageState3 = massageStateManager3.State;
			massageState3.recentLevels.RemoveAt(0);
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 260 Invalid \"Jump target not found in method: 0x1805119E0\"");
		throw new NullReferenceException();
	}

	public unsafe static void ModifyEffect(MassageState state, ref float relaxation, ref float arousal, bool arousalCounts)
	{
		//IL_0056: Unknown result type (might be due to invalid IL or missing references)
		//IL_005b: Expected Obj, but got Unknown
		//IL_003e: Expected Obj, but got I4
		//IL_0097: Unknown result type (might be due to invalid IL or missing references)
		//IL_009c: Expected Obj, but got Unknown
		//IL_007f: Expected Obj, but got I4
		//IL_0143: Expected Obj, but got I4
		//IL_01e8: Expected Obj, but got I
		//IL_0355: Expected VT, but got I4
		//IL_0169: Unknown result type (might be due to invalid IL or missing references)
		//IL_016e: Expected Obj, but got Unknown
		//IL_01d3: Expected Obj, but got I
		//IL_01fe: Expected VT, but got I4
		//IL_01be: Expected Obj, but got I
		//IL_02af: Expected VT, but got Ref
		//IL_01a9: Expected Obj, but got I
		//IL_0243: Expected VT, but got Ref
		//IL_0243: Expected F4, but got VT
		//IL_0253: Expected VT, but got Ref
		Mood mood = Get(state);
		if (mood == Mood.None)
		{
			return;
		}
		Vector2 vector = Multiplier(mood);
		object obj;
		if (!(relaxation.m_value > 0f))
		{
			obj = 0;
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433350");
			object obj2 = default;
			obj = obj2 ^ 1;
			float num = 1f;
		}
		bool flag = !(arousal.m_value > 0f);
		bool flag2 = false;
		if (!flag)
		{
			flag2 = arousalCounts;
		}
		object obj3;
		if (!flag2)
		{
			obj3 = 0;
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433350");
			object obj4 = default;
			obj3 = obj4 ^ 1;
			float num = 1f;
		}
		if (relaxation.m_value > 0f)
		{
			float value = (float)vector * relaxation.m_value;
			relaxation.m_value = value;
		}
		float value2 = arousal.m_value;
		float num2 = default;
		if (arousal.m_value > 0f)
		{
			value2 = num2 * arousal.m_value;
			arousal.m_value = value2;
		}
		UnityEngine.Object obj5 = Instance;
		if (!(Instance != null) || !(MassageGaugeUI.Instance != null))
		{
			return;
		}
		object obj6 = mood - 1;
		bool flag3 = mood == Mood.Tense;
		object obj8;
		if (!flag3)
		{
			object obj7 = obj6 - 1;
			if (!flag3)
			{
				if ((nint)obj7 != 1)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v97 @ rbx_v4 (UnityEngine.Object)+5C]");
					obj8 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v97 @ rbx_v4 (UnityEngine.Object)+8C]");
					obj8 = 0;
				}
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v97 @ rbx_v4 (UnityEngine.Object)+7C]");
				obj8 = 0;
			}
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v97 @ rbx_v4 (UnityEngine.Object)+6C]");
			obj8 = 0;
		}
		bool flag4 = obj == null;
		Color color = (Color)arousalCounts;
		RectTransform rectTransform = null;
		object obj9 = default;
		if (!flag4)
		{
			bool isOn = MRouteMassage.IsOn;
			color = (Color)arousalCounts;
			rectTransform = null;
			if (!isOn)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502710");
				MassageGaugeUI massageGaugeUI = default;
				RectTransform relaxationRect = massageGaugeUI.RelaxationRect;
				Instance.Popup(relaxationRect, (float)vector, (Color)(&obj9));
				obj9 = obj8;
				color = (Color)(&obj9);
				rectTransform = relaxationRect;
			}
		}
		if (obj3 != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502710");
			MassageGaugeUI massageGaugeUI2 = default;
			RectTransform arousalRect = massageGaugeUI2.ArousalRect;
			Instance.Popup(arousalRect, num2, (Color)(&obj9));
		}
	}

	private unsafe Color ColorOf(Mood mood)
	{
		//IL_000e: Expected Obj, but got I4
		//IL_00a0: Expected F4, but got VT
		//IL_009b: Expected native int or pointer, but got VT
		//IL_0025: Unknown result type (might be due to invalid IL or missing references)
		//IL_002a: Expected Obj, but got Unknown
		//IL_008c: Expected F4, but got VT
		//IL_0087: Expected native int or pointer, but got VT
		//IL_0078: Expected F4, but got VT
		//IL_0073: Expected native int or pointer, but got VT
		//IL_0064: Expected F4, but got VT
		//IL_005f: Expected native int or pointer, but got VT
		object obj = mood - 1;
		object obj2 = default;
		Color color = default;
		if (obj2 == null)
		{
			object obj3 = obj - 1;
			if (obj2 == null)
			{
				if ((nint)obj3 != 1)
				{
					((Color*)(nint)color)->r = (float)noneColor;
					return color;
				}
				((Color*)(nint)color)->r = (float)languidColor;
				return color;
			}
			((Color*)(nint)color)->r = (float)excitedColor;
			return color;
		}
		((Color*)(nint)color)->r = (float)tenseColor;
		return color;
	}

	private unsafe void BuildBadge()
	{
		//IL_0092: Expected VT, but got Obj
		//IL_00bd: Expected VT, but got Obj
		//IL_0155: Expected VT, but got Obj
		//IL_00f0: Expected I, but got Obj
		//IL_0100: Expected Obj, but got I
		//IL_0126: Expected VT, but got Obj
		//IL_01e8: Expected VT, but got Obj
		//IL_0183: Expected I, but got Obj
		//IL_0193: Expected Obj, but got I
		//IL_027b: Expected VT, but got Obj
		//IL_0216: Expected I, but got Obj
		//IL_0226: Expected Obj, but got I
		//IL_0348: Expected VT, but got Obj
		//IL_02a9: Expected I, but got Obj
		//IL_02b9: Expected Obj, but got I
		//IL_0f91: Expected I, but got Obj
		//IL_0442: Expected VT, but got Obj
		//IL_0fd5: Expected I, but got Obj
		//IL_0495: Expected VT, but got Obj
		//IL_04df: Expected VT, but got Obj
		//IL_0ff1: Expected I, but got Obj
		//IL_1011: Expected F4, but got I
		//IL_1033: Expected Obj, but got I
		//IL_0527: Expected Obj, but got VT
		//IL_0536: Expected VT, but got Obj
		//IL_05a4: Expected VT, but got Obj
		//IL_065d: Expected VT, but got F4
		//IL_066e: Expected Obj, but got I4
		//IL_0676: Expected Obj, but got I4
		//IL_067e: Expected VT, but got Obj
		//IL_0736: Expected VT, but got F4
		//IL_0745: Expected Obj, but got I
		//IL_0752: Expected VT, but got Obj
		//IL_0790: Expected VT, but got Obj
		//IL_07ab: Expected VT, but got F4
		//IL_07cc: Expected VT, but got Obj
		//IL_0875: Expected VT, but got Obj
		//IL_07ff: Expected I, but got Obj
		//IL_080f: Expected Obj, but got I
		//IL_0830: Expected VT, but got F4
		//IL_0919: Expected VT, but got Obj
		//IL_08a3: Expected I, but got Obj
		//IL_08b3: Expected Obj, but got I
		//IL_08d4: Expected VT, but got F4
		//IL_09dd: Expected VT, but got F4
		//IL_09ff: Expected VT, but got Obj
		//IL_0947: Expected I, but got Obj
		//IL_0957: Expected Obj, but got I
		//IL_0978: Expected VT, but got F4
		//IL_0a31: Expected VT, but got F4
		//IL_0a4f: Expected VT, but got Obj
		//IL_0aac: Expected VT, but got F4
		//IL_0abb: Expected Obj, but got I
		//IL_0ac8: Expected VT, but got Obj
		//IL_0b5d: Expected VT, but got F4
		//IL_0b6c: Expected Obj, but got I
		//IL_0b79: Expected VT, but got Obj
		//IL_0b94: Expected VT, but got Ref
		//IL_0bb2: Expected VT, but got I
		//IL_0bdf: Expected VT, but got I4
		//IL_0c26: Expected VT, but got Obj
		//IL_0c66: Expected Obj, but got I4
		//IL_0c75: Expected VT, but got Obj
		//IL_0cb5: Expected Obj, but got I4
		//IL_0cc4: Expected VT, but got Obj
		//IL_0d04: Expected Obj, but got I4
		//IL_0d13: Expected VT, but got Obj
		//IL_0d5b: Expected VT, but got Obj
		//IL_0d93: Expected Obj, but got I
		//IL_0da0: Expected VT, but got Obj
		//IL_0dbb: Expected VT, but got Ref
		//IL_10d1: Expected VT, but got I
		//IL_10e1: Expected F4, but got I
		//IL_10f3: Expected VT, but got Ref
		//IL_0e37: Expected Obj, but got I
		//IL_0e3f: Expected Obj, but got Ref
		//IL_0e49: Expected VT, but got Obj
		//IL_0e8b: Expected Obj, but got Ref
		//IL_0e95: Expected VT, but got Obj
		RectTransform rectTransform;
		if (anchor != null)
		{
			rectTransform = anchor;
		}
		else
		{
			RectTransform rectTransform2 = AutoAnchor();
			rectTransform = rectTransform2;
		}
		if (!(rectTransform != null))
		{
			return;
		}
		Type[] array = new Type[4];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		Type[] array2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		GameObject gameObject;
		int num5;
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v753 @ rdx_v112 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				array2 = null;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v989 @ rdx_v110 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				array2 = null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(HorizontalLayoutGroup));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1136 @ rdx_v108 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				array2 = null;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type5 = default;
					throw type5;
				}
			}
			array[2] = typeFromHandle3;
			Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(ContentSizeFitter));
			if ((object)typeFromHandle4 != null)
			{
				nint num4 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1225 @ rdx_v106 (Il2CppClass<System.Type[]>)+40]");
				object obj6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj7 = default;
				bool flag5 = obj7 == null;
				array2 = null;
				Type type6 = typeFromHandle4;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type7 = default;
					throw type7;
				}
			}
			array[3] = typeFromHandle4;
			gameObject = new GameObject("MoodBadge", array);
			bool flag6 = (object)gameObject == null;
			num5 = 0;
			text = "MoodBadge";
			array2 = array;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag6)
			{
				Transform transform = gameObject.transform;
				if ((object)transform == null)
				{
					badgeRect = null;
					text = null;
					goto IL_0416;
				}
				bool flag7 = (object)transform.GetType() != typeof(RectTransform);
				Transform transform2 = null;
				if (!flag7)
				{
					transform2 = transform;
				}
				bool flag8 = (object)transform2 == null;
				num5 = 0;
				nint num6 = (nint)typeof(RectTransform);
				array2 = array;
				if (!flag8)
				{
					badgeRect = (RectTransform)transform2;
					bool flag9 = (object)transform.GetType() != typeof(RectTransform);
					text = null;
					if (!flag9)
					{
						text = (string)(object)transform;
					}
					bool flag10 = text == null;
					num5 = 0;
					array2 = array;
					nint num7 = (nint)typeof(RectTransform);
					if (!flag10)
					{
						goto IL_0416;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
					num6 = num7;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				throw new IndexOutOfRangeException();
			}
		}
		goto IL_0eb5;
		IL_0eb5:
		throw new NullReferenceException();
		IL_0416:
		bool flag11 = (object)badgeRect == null;
		num5 = 0;
		array2 = array;
		runtimeTypeHandle = (RuntimeTypeHandle)badgeRect;
		if (!flag11)
		{
			badgeRect.SetParent(rectTransform, worldPositionStays: false);
			bool flag12 = (object)badgeRect == null;
			num5 = 0;
			text = (string)(object)rectTransform;
			array2 = null;
			runtimeTypeHandle = (RuntimeTypeHandle)badgeRect;
			if (!flag12)
			{
				Vector2 vector = default;
				badgeRect.pivot = vector;
				badgeRect.anchorMax = vector;
				badgeRect.anchorMin = vector;
				runtimeTypeHandle = (RuntimeTypeHandle)badgeRect;
				nint num8 = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v514 @ rax_v60 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				nint num9 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v475 @ rdx_v45 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				float num10 = 0f;
				bool flag13 = (object)badgeRect == null;
				num5 = 0;
				text = (string)num9;
				array2 = null;
				if (!flag13)
				{
					badgeRect.anchoredPosition = vector;
					num10 = badgeHeight;
					bool flag14 = (object)badgeRect == null;
					Vector2 vector2 = vector;
					num5 = 0;
					text = (string)vector;
					array2 = null;
					runtimeTypeHandle = (RuntimeTypeHandle)badgeRect;
					if (!flag14)
					{
						badgeRect.sizeDelta = vector;
						Image image = (badgeImage = gameObject.GetComponent<Image>());
						num10 = badgeHeight * 0.5f;
						RoundedSprite.Apply(badgeImage, num10);
						runtimeTypeHandle = (RuntimeTypeHandle)badgeImage;
						bool flag15 = (object)badgeImage == null;
						vector2 = vector;
						num5 = 0;
						text = (string)(object)image;
						array2 = null;
						if (!flag15)
						{
							IntPtr value = runtimeTypeHandle.value;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1581 @ r8_v23 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
							HorizontalLayoutGroup component = gameObject.GetComponent<HorizontalLayoutGroup>();
							float num11 = badgeHeight * 0.4f;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
							int num12 = default;
							int num13 = default;
							RectOffset rectOffset = new RectOffset(num12, num12, 0, num13);
							bool flag16 = (object)component == null;
							vector2 = (Vector2)num11;
							num5 = 0;
							text = (string)num12;
							array2 = (Type[])num12;
							runtimeTypeHandle = (RuntimeTypeHandle)rectOffset;
							if (!flag16)
							{
								component.padding = rectOffset;
								num10 = badgeHeight * 0.2f;
								component.spacing = num10;
								component.childAlignment = TextAnchor.MiddleCenter;
								component.childControlHeight = true;
								component.childControlWidth = true;
								component.childForceExpandHeight = false;
								component.childForceExpandWidth = false;
								ContentSizeFitter component2 = gameObject.GetComponent<ContentSizeFitter>();
								bool flag17 = (object)component2 == null;
								vector2 = (Vector2)num11;
								num5 = 0;
								text = (string)0;
								array2 = null;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag17)
								{
									component2.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
									Type[] array3 = new Type[3];
									Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
									bool flag18 = array3 == null;
									vector2 = (Vector2)num11;
									num5 = 0;
									text = null;
									array2 = null;
									runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
									if (!flag18)
									{
										if ((object)typeFromHandle5 != null)
										{
											nint num14 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1631 @ rdx_v100 (Il2CppClass<System.Type[]>)+40]");
											object obj8 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj9 = default;
											bool flag19 = obj9 == null;
											vector2 = (Vector2)num11;
											num5 = 0;
											array2 = null;
											Type type8 = typeFromHandle5;
											if (flag19)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												Type type9 = default;
												throw type9;
											}
										}
										array3[0] = typeFromHandle5;
										Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
										if ((object)typeFromHandle6 != null)
										{
											nint num15 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1659 @ rdx_v98 (Il2CppClass<System.Type[]>)+40]");
											object obj10 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj11 = default;
											bool flag20 = obj11 == null;
											vector2 = (Vector2)num11;
											num5 = 0;
											array2 = null;
											Type type10 = typeFromHandle6;
											if (flag20)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												Type type11 = default;
												throw type11;
											}
										}
										array3[1] = typeFromHandle6;
										Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
										if ((object)typeFromHandle7 != null)
										{
											nint num16 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1687 @ rdx_v96 (Il2CppClass<System.Type[]>)+40]");
											object obj12 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj13 = default;
											bool flag21 = obj13 == null;
											vector2 = (Vector2)num11;
											num5 = 0;
											array2 = null;
											Type type12 = typeFromHandle7;
											if (flag21)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												IntPtr intPtr = default;
												throw intPtr;
											}
										}
										array3[2] = typeFromHandle7;
										GameObject gameObject2 = new GameObject("Dot", array3);
										bool flag22 = (object)gameObject2 == null;
										vector2 = (Vector2)num11;
										num5 = 0;
										text = "Dot";
										array2 = array3;
										runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
										if (!flag22)
										{
											Transform transform3 = gameObject2.transform;
											bool flag23 = (object)transform3 == null;
											vector2 = (Vector2)num11;
											num5 = 0;
											text = null;
											array2 = array3;
											runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
											if (!flag23)
											{
												transform3.SetParent(badgeRect, worldPositionStays: false);
												float num17 = badgeHeight * 0.3f;
												LayoutElement component3 = gameObject2.GetComponent<LayoutElement>();
												bool flag24 = (object)component3 == null;
												vector2 = (Vector2)num11;
												num5 = 0;
												text = (string)0;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
												if (!flag24)
												{
													component3.minHeight = num17;
													component3.preferredHeight = num17;
													component3.minWidth = num17;
													component3.preferredWidth = num17;
													Image component4 = gameObject2.GetComponent<Image>();
													float num18 = num17 * 0.5f;
													RoundedSprite.Apply(component4, num18);
													bool flag25 = (object)component4 == null;
													num10 = num18;
													vector2 = (Vector2)num11;
													num5 = 0;
													text = (string)0;
													array2 = null;
													runtimeTypeHandle = (RuntimeTypeHandle)component4;
													if (!flag25)
													{
														Vector2 vector3 = default;
														component4.color = (Color)(&vector3);
														component4.raycastTarget = false;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
														vector2 = (Vector2)0;
														num5 = badgeFontSize;
														Font font = default;
														Text text2 = (badgeText = TooltipPanel.NewText("Name", badgeRect, "", badgeFontSize, (Color)num13, font));
														bool flag26 = (object)badgeText == null;
														num10 = num18;
														text = (string)(object)text2;
														array2 = (Type[])(object)"";
														runtimeTypeHandle = (RuntimeTypeHandle)badgeText;
														if (!flag26)
														{
															badgeText.fontStyle = FontStyle.Bold;
															bool flag27 = (object)badgeText == null;
															num10 = num18;
															text = (string)1;
															array2 = null;
															runtimeTypeHandle = (RuntimeTypeHandle)badgeText;
															if (!flag27)
															{
																badgeText.alignment = TextAnchor.MiddleCenter;
																bool flag28 = (object)badgeText == null;
																num10 = num18;
																text = (string)4;
																array2 = null;
																runtimeTypeHandle = (RuntimeTypeHandle)badgeText;
																if (!flag28)
																{
																	badgeText.horizontalOverflow = HorizontalWrapMode.Overflow;
																	bool flag29 = (object)badgeText == null;
																	num10 = num18;
																	text = (string)1;
																	array2 = null;
																	runtimeTypeHandle = (RuntimeTypeHandle)badgeText;
																	if (!flag29)
																	{
																		GameObject gameObject3 = badgeText.gameObject;
																		bool flag30 = (object)gameObject3 == null;
																		num10 = num18;
																		text = null;
																		array2 = null;
																		runtimeTypeHandle = (RuntimeTypeHandle)badgeText;
																		if (!flag30)
																		{
																			Outline outline = gameObject3.AddComponent<Outline>();
																			bool flag31 = (object)outline == null;
																			num10 = num18;
																			text = (string)0;
																			array2 = null;
																			runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
																			if (!flag31)
																			{
																				outline.effectColor = (Color)(&vector3);
																				outline.effectDistance = vector;
																				if (panelAnchor != null)
																				{
																					rectTransform = panelAnchor;
																				}
																				TooltipPanel.Style panelStyle = PanelStyle;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1798 @ rax_v121 (TooltipPanel+Style)+40]");
																				vector2 = (Vector2)0;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1798 @ rax_v121 (TooltipPanel+Style)+50]");
																				num10 = 0f;
																				object obj14 = default;
																				RectTransform rectTransform3 = TooltipPanel.Build("MoodPanel", rectTransform, (TooltipPanel.Style)(&obj14));
																				panelContent = rectTransform3;
																				HoverTooltip hoverTooltip = gameObject.AddComponent<HoverTooltip>();
																				bool flag32 = (object)panelContent == null;
																				num5 = 0;
																				text = (string)0;
																				array2 = (Type[])(&obj14);
																				runtimeTypeHandle = (RuntimeTypeHandle)panelContent;
																				if (!flag32)
																				{
																					GameObject tooltip = panelContent.gameObject;
																					bool flag33 = (object)hoverTooltip == null;
																					num5 = 0;
																					text = null;
																					array2 = (Type[])(&obj14);
																					runtimeTypeHandle = (RuntimeTypeHandle)panelContent;
																					if (!flag33)
																					{
																						hoverTooltip.SetTooltip(tooltip);
																						return;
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
							}
						}
					}
				}
			}
		}
		goto IL_0eb5;
	}

	private RectTransform AutoAnchor()
	{
		//IL_008c: Expected VT, but got Obj
		//IL_00c1: Expected I, but got Obj
		//IL_00d7: Expected I, but got Obj
		//IL_02e5: Expected I, but got Obj
		UnityEngine.Object obj;
		if (SelfActions.Instance != null)
		{
			SelfActions selfActions = SelfActions.Instance;
			if ((object)SelfActions.Instance == null)
			{
				goto IL_02a6;
			}
			obj = selfActions.suspicionAnchor;
		}
		else
		{
			obj = null;
		}
		if (obj != null)
		{
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			if (array != null)
			{
				bool flag = (object)typeFromHandle == null;
				nint num = unchecked((nint)null);
				if (!flag)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ rdx_v20 (Il2CppClass<System.Type[]>)+40]");
					num = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj2 = default;
					if (obj2 == null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj3 = default;
						throw obj3;
					}
				}
				if (array.Length <= 0)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					Type[] array2 = null;
					goto IL_030d;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject("MoodAnchor", array);
				if ((object)gameObject != null)
				{
					Transform transform = gameObject.transform;
					if ((object)transform != null)
					{
						bool flag2 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag2)
						{
							transform2 = transform;
						}
						bool flag3 = (object)transform2 == null;
						num = (nint)typeof(RectTransform);
						Type[] array2 = array;
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag3)
						{
							transform2.SetParent((Transform)obj, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							((RectTransform)transform2).sizeDelta = vector;
							return (RectTransform)transform2;
						}
						goto IL_030d;
					}
				}
			}
			goto IL_02a6;
		}
		return null;
		IL_02a6:
		return (RectTransform)(object)new NullReferenceException();
		IL_030d:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		goto IL_02a6;
	}

	private unsafe void Refresh()
	{
		//IL_01a8: Expected Obj, but got I4
		//IL_0110: Expected VT, but got Ref
		//IL_00c2: Unknown result type (might be due to invalid IL or missing references)
		//IL_00c7: Expected Obj, but got Unknown
		if (!(badgeImage != null) || !(MassageStateManager.Instance != null))
		{
			return;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		Mood mood = Get(massageStateManager.State);
		Font currentFont = LanguageManager.GetCurrentFont();
		bool flag = currentFont == null;
		bool flag2 = !flag;
		Font font = currentFont;
		if (!flag2)
		{
			Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			font = builtinResource;
		}
		object obj = mood - 1;
		bool flag3 = mood == Mood.Tense;
		if (!flag3)
		{
			object obj2 = obj - 1;
			if (!flag3 && (nint)obj2 == 1)
			{
			}
		}
		object obj3 = default;
		badgeImage.color = (Color)(&obj3);
		badgeText.font = font;
		string text = Key(mood);
		string key = "mood_name_" + text;
		string text2 = LanguageManager.GetText(key);
		badgeText.text = text2;
		FillPanel(mood, font);
	}

	private unsafe void FillPanel(Mood mood, Font font)
	{
		//IL_0008: Expected Obj, but got Ref
		//IL_08e6: Expected Obj, but got Ref
		//IL_0111: Expected Obj, but got Ref
		//IL_00ca: Expected I, but got Obj
		//IL_014c: Expected I, but got Obj
		//IL_015c: Expected Obj, but got I
		//IL_01e8: Expected I, but got Obj
		//IL_01f8: Expected Obj, but got I
		//IL_026d: Expected I, but got Obj
		//IL_027d: Expected Obj, but got I
		//IL_02f2: Expected I, but got Obj
		//IL_0302: Expected Obj, but got I
		//IL_0377: Expected I, but got Obj
		//IL_0387: Expected Obj, but got I
		//IL_03fc: Expected I, but got Obj
		//IL_040c: Expected Obj, but got I
		//IL_0489: Expected I, but got Obj
		//IL_0499: Expected Obj, but got I
		//IL_04bb: Expected Obj, but got I4
		//IL_05b5: Expected VT, but got Ref
		//IL_051f: Expected I, but got Obj
		//IL_052f: Expected Obj, but got I
		//IL_0551: Expected Obj, but got I4
		//IL_0631: Expected Obj, but got I4
		//IL_0a51: Expected VT, but got Ref
		//IL_0a5f: Expected VT, but got Ref
		//IL_0657: Unknown result type (might be due to invalid IL or missing references)
		//IL_065c: Expected Obj, but got Unknown
		//IL_0ad4: Expected Obj, but got Ref
		//IL_0795: Expected Obj, but got I4
		//IL_079f: Expected Obj, but got I4
		//IL_089a: Unknown result type (might be due to invalid IL or missing references)
		//IL_089f: Expected Obj, but got Unknown
		//IL_0813: Expected VT, but got Ref
		object obj2 = default;
		object obj = (object)(&obj2);
		if (!(panelContent != null))
		{
			return;
		}
		TooltipPanel.Clear(panelContent);
		TooltipPanel.Style panelStyle = PanelStyle;
		Vector2 vector = Multiplier(mood);
		object[] array = new object[9];
		IntPtr intPtr = default;
		string text = ((Enum)(&intPtr)).ToString();
		string text2 = text.ToLowerInvariant();
		string key = "mood_name_" + text2;
		string text3 = LanguageManager.GetText(key);
		if (text3 != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj3 = default;
			if (obj3 == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj4 = default;
				throw obj4;
			}
		}
		array[0] = text3;
		object obj5 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 112));
		_ = window;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj6 = default;
		if (obj6 != null)
		{
			nint num2 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v722 @ rdx_v97 (Il2CppClass<System.Object[]>)+40]");
			object obj7 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj8 = default;
			bool flag = obj8 == null;
			object obj9 = obj6;
			if (flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj10 = default;
				throw obj10;
			}
		}
		array[1] = obj6;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		int num3 = Sum(massageStateManager.State);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj11 = default;
		if (obj11 != null)
		{
			nint num4 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v864 @ rdx_v95 (Il2CppClass<System.Object[]>)+40]");
			object obj12 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj13 = default;
			bool flag2 = obj13 == null;
			object obj14 = obj11;
			if (flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj15 = default;
				throw obj15;
			}
		}
		array[2] = obj11;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj16 = default;
		if (obj16 != null)
		{
			nint num5 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v931 @ rdx_v93 (Il2CppClass<System.Object[]>)+40]");
			object obj17 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj18 = default;
			bool flag3 = obj18 == null;
			object obj19 = obj16;
			if (flag3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj20 = default;
				throw obj20;
			}
		}
		array[3] = obj16;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj21 = default;
		if (obj21 != null)
		{
			nint num6 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v996 @ rdx_v91 (Il2CppClass<System.Object[]>)+40]");
			object obj22 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj23 = default;
			bool flag4 = obj23 == null;
			object obj24 = obj21;
			if (flag4)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj25 = default;
				throw obj25;
			}
		}
		array[4] = obj21;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj26 = default;
		if (obj26 != null)
		{
			nint num7 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1096 @ rdx_v89 (Il2CppClass<System.Object[]>)+40]");
			object obj27 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj28 = default;
			bool flag5 = obj28 == null;
			object obj29 = obj26;
			if (flag5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj30 = default;
				throw obj30;
			}
		}
		array[5] = obj26;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object obj31 = default;
		if (obj31 != null)
		{
			nint num8 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1332 @ rdx_v87 (Il2CppClass<System.Object[]>)+40]");
			object obj32 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj33 = default;
			bool flag6 = obj33 == null;
			object obj34 = obj31;
			if (flag6)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				string text4 = default;
				throw text4;
			}
		}
		array[6] = obj31;
		float num9 = default;
		string text5 = num9.ToString("0.#");
		if (text5 != null)
		{
			nint num10 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1378 @ rdx_v85 (Il2CppClass<System.Object[]>)+40]");
			object obj35 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj36 = default;
			bool flag7 = obj36 == null;
			object obj37 = 0;
			string text6 = text5;
			if (flag7)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				string text7 = default;
				throw text7;
			}
		}
		array[7] = text5;
		float num11 = default;
		string text8 = num11.ToString("0.#");
		if (text8 != null)
		{
			nint num12 = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1407 @ rdx_v83 (Il2CppClass<System.Object[]>)+40]");
			object obj38 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj39 = default;
			bool flag8 = obj39 == null;
			object obj37 = 0;
			string text9 = text8;
			if (flag8)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj40 = default;
				throw obj40;
			}
		}
		array[8] = text8;
		string text10 = LanguageManager.GetText("mood_tooltip_title");
		string title = string.Format(text10, array);
		_ = panelStyle.width;
		TooltipPanel.Style style = (TooltipPanel.Style)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+10]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+20]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+30]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+40]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+50]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+58]");
		_ = 0;
		Transform row = TooltipPanel.AddTitle(panelContent, title, style, font);
		object obj41 = mood - 1;
		bool flag9 = mood == Mood.Tense;
		if (!flag9)
		{
			object obj42 = obj41 - 1;
			if (!flag9 && (nint)obj42 == 1)
			{
			}
		}
		Color color = default;
		TooltipPanel.AddDot(row, (Color)(&color));
		TooltipPanel.Style style2 = (TooltipPanel.Style)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
		_ = panelStyle.width;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+10]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+20]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+30]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+40]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+50]");
		_ = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+58]");
		_ = 0;
		TooltipPanel.AddDivider(panelContent, style2);
		string text11 = ((Enum)(&color)).ToString();
		string text12 = text11.ToLowerInvariant();
		string key2 = "mood_tooltip_" + text12;
		string text13 = LanguageManager.GetText(key2);
		string text14 = string.Format(text13, array);
		bool flag10 = mood == Mood.Tense;
		string text15 = text14;
		if (!flag10)
		{
			string text16 = LanguageManager.GetText("mood_tooltip_sum");
			string text17 = string.Format(text16, array);
			string text18 = text14 + "\n" + text17;
			text15 = text18;
		}
		string text19 = text15.Replace("\\n", "\n");
		string[] array2 = text19.Split('\n');
		object obj43 = 0;
		object obj44 = 0;
		while ((nint)obj44 < array2.Length)
		{
			string text20 = array2[obj43].Trim();
			if (text20.Length > 0)
			{
				TooltipPanel.Style style3 = (TooltipPanel.Style)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 128));
				_ = panelStyle.width;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+10]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+20]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+30]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+40]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+50]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v6 (TooltipPanel+Style)+58]");
				_ = 0;
				TooltipPanel.AddBullet(panelContent, array2[obj43], style3, font);
			}
			obj43++;
			obj44 = obj43;
		}
	}

	private void Punch()
	{
		if (badgeRect != null)
		{
			if (punchRoutine != null)
			{
				StopCoroutine(punchRoutine);
			}
			_003CPunchRoutine_003Ed__61 obj = new _003CPunchRoutine_003Ed__61(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
			punchRoutine = coroutine;
		}
	}

	[IteratorStateMachine(typeof(_003CPunchRoutine_003Ed__61))]
	private IEnumerator PunchRoutine()
	{
		_003CPunchRoutine_003Ed__61 obj = new _003CPunchRoutine_003Ed__61(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private void Popup(RectTransform gauge, float multiplier, Color color)
	{
		//IL_008a: Expected VT, but got F4
		if (gauge != null)
		{
			GameObject gameObject = gauge.gameObject;
			if (gameObject.activeInHierarchy)
			{
				_003CPopupRoutine_003Ed__63 obj = new _003CPopupRoutine_003Ed__63(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.gauge = gauge;
				obj.multiplier = multiplier;
				obj.color = (Color)color.r;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}
	}

	[IteratorStateMachine(typeof(_003CPopupRoutine_003Ed__63))]
	private IEnumerator PopupRoutine(RectTransform gauge, float multiplier, Color color)
	{
		//IL_0031: Expected VT, but got F4
		_003CPopupRoutine_003Ed__63 obj = new _003CPopupRoutine_003Ed__63(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.gauge = gauge;
		obj.multiplier = multiplier;
		obj.color = (Color)color.r;
		return obj;
	}

	public ArinMood()
	{
		//IL_002c: Expected VT, but got I4
		//IL_003d: Expected VT, but got I4
		//IL_004e: Expected VT, but got I4
		//IL_00db: Expected VT, but got I4
		//IL_00f0: Expected VT, but got I8
		//IL_0161: Expected VT, but got I4
		_ = 1036831949;
		excitedMultiplier = (Vector2)1036831949;
		_ = 1069547520;
		languidMultiplier = (Vector2)1067030938;
		_ = 1056964608;
		badgeHeight = 44f;
		badgeFontSize = 24;
		autoAnchorGap = 12f;
		_ = 4285234060L;
		_ = 4292377679L;
		Color color = default;
		noneColor = color;
		_ = 4285417189L;
		tenseColor = color;
		_ = 4291854235L;
		excitedColor = color;
		_ = 4290961651L;
		panelWidth = 520f;
		panelPivot = (Vector2)1065353216;
		_ = 1065353216;
		panelOffset = (Vector2)3248488448L;
		_ = 3248488448L;
		panelTitleFontSize = 26;
		panelFontSize = 21;
		languidColor = color;
		_ = 4281024090L;
		panelColor = color;
		_ = 4280166971L;
		panelBorderColor = color;
		_ = 4282018496L;
		panelTextColor = color;
		popupOffset = (Vector2)1096810496;
		popupFontSize = 26;
		popupRise = 36f;
		panelBulletColor = color;
		popupDuration = 1.2f;
	}
}
