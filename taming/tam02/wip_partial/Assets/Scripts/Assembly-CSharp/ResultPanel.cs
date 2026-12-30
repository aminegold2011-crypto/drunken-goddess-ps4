using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class ResultPanel : MonoBehaviour
{
	public class LevelUp
	{
		public string part;

		public int from;

		public int to;
	}

	public class Data
	{
		public MassageEnding.EndReason reason;

		public string rank;

		public float affectionBefore;

		public float affectionAfter;

		public float sGain;

		public float mGain;

		public int rageCount;

		public int actionsDone;

		public int successfulActions;

		public int stiffRelieved;

		public int stiffTotal;

		public int requestsObeyed;

		public int requestsGiven;

		public float scorePercent;

		public int refusals;

		public float actionPoints;

		public float stiffPoints;

		public int nextVisitDays;

		public float ragePoints;

		public float refusalPoints;

		public float sStart;

		public float mStart;

		public float sNow;

		public float mNow;

		public int smChoice;

		public List<LevelUp> levelUps;

		public bool late;

		public int tweetMood;

		public float tweetBonus;

		public Data()
		{
			List<LevelUp> list = new List<LevelUp>();
			levelUps = list;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}
	}

	[CompilerGenerated]
	private sealed class _003CShakeStamp_003Ed__42 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ResultPanel _003C_003E4__this;

		private Vector2 _003Corigin_003E5__2;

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
		public _003CShakeStamp_003Ed__42(int _003C_003E1__state)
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
			//IL_00dd: Expected I4, but got I8
			//IL_0275: Expected I4, but got Obj
			//IL_0167: Unknown result type (might be due to invalid IL or missing references)
			//IL_016c: Expected F4, but got Unknown
			//IL_018d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0192: Expected F4, but got Unknown
			ResultPanel resultPanel = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					if (!(resultPanel.rankStamp != null))
					{
						goto IL_0259;
					}
					if ((object)resultPanel.rankStamp != null)
					{
						Vector2 anchoredPosition = resultPanel.rankStamp.anchoredPosition;
						_003Corigin_003E5__2 = anchoredPosition;
						_003Ct_003E5__3 = 0f;
						goto IL_02a1;
					}
				}
				goto IL_0267;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_0259;
			}
			_003C_003E1__state = -1;
			float deltaTime = Time.deltaTime;
			float num = deltaTime + _003Ct_003E5__3;
			_003Ct_003E5__3 = num;
			goto IL_02a1;
			IL_02a1:
			Vector2 anchoredPosition2 = default;
			if (0.25f > _003Ct_003E5__3)
			{
				float num2 = _003Ct_003E5__3 * 4f;
				float num3 = 1f - num2;
				float num4 = num3 * 10f;
				if ((object)_003C_003E4__this != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
					float minInclusive = num4 ^ 0;
					float num5 = UnityEngine.Random.Range(minInclusive, num4);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
					float minInclusive2 = num4 ^ 0;
					float num6 = UnityEngine.Random.Range(minInclusive2, num4);
					if ((object)resultPanel.rankStamp != null)
					{
						resultPanel.rankStamp.anchoredPosition = anchoredPosition2;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)_003C_003E4__this != null && (object)resultPanel.rankStamp != null)
			{
				resultPanel.rankStamp.anchoredPosition = anchoredPosition2;
				goto IL_0259;
			}
			goto IL_0267;
			IL_0267:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0259:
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
	private sealed class _003CShowRoutine_003Ed__41 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ResultPanel _003C_003E4__this;

		private float _003Ct_003E5__2;

		private List<CanvasGroup>.Enumerator _003C_003E7__wrap2;

		private CanvasGroup _003Crow_003E5__4;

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
		public _003CShowRoutine_003Ed__41(int _003C_003E1__state)
		{
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		unsafe void IDisposable.Dispose()
		{
			//IL_005a: Unknown result type (might be due to invalid IL or missing references)
			//IL_005f: Expected VT, but got Unknown
			//IL_0068: Expected Ref, but got VT
			if (_003C_003E1__state == -3 || _003C_003E1__state == 4)
			{
				_ = 4294967295L;
				object obj = default;
				List<CanvasGroup>.Enumerator enumerator = (List<CanvasGroup>.Enumerator)(obj + 48);
				((List<CanvasGroup>.Enumerator*)enumerator)->Dispose();
			}
		}

		private bool MoveNext()
		{
			//IL_0061: Expected Obj, but got I
			//IL_0028: Expected Obj, but got I8
			//IL_0042: Expected Obj, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v46 @ stack_8_v1+10]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v46 @ stack_8_v1+10]");
			if ((nint)0 <= (nint)6)
			{
				object obj2 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v67 @ r8_v1+5C00A0+v49 @ rax_v5*4]");
				object obj3 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v69 @ rcx_v3 (should have been resolved before IL gen)");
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
			List<CanvasGroup>.Enumerator enumerator = (List<CanvasGroup>.Enumerator)(this + 48);
			((List<CanvasGroup>.Enumerator*)enumerator)->Dispose();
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
	private Button continueButton;

	[SerializeField]
	private Text titleText;

	[SerializeField]
	private RectTransform rankStamp;

	[SerializeField]
	private Text rankText;

	[SerializeField]
	private Text reasonText;

	[SerializeField]
	private RectTransform rowContainer;

	[SerializeField]
	private Text hintText;

	[SerializeField]
	private CanvasGroup nextVisitGroup;

	[SerializeField]
	private Text nextVisitLabel;

	[SerializeField]
	private Text nextVisitText;

	[Header("Rows")]
	[SerializeField]
	private int rowFontSize;

	[SerializeField]
	private float rowHeight;

	[Tooltip("Height of the small breakdown rows under a main row (score ingredients, orders)")]
	[SerializeField]
	private float subRowHeight;

	[Tooltip("Space between the row groups (performance / relationship / progress)")]
	[SerializeField]
	private float groupSpacing;

	[SerializeField]
	private Color labelColor;

	[SerializeField]
	private Color valueColor;

	[SerializeField]
	private Color gainColor;

	[SerializeField]
	private Color lossColor;

	[Header("Rank Colors")]
	[SerializeField]
	private Color rankSColor;

	[SerializeField]
	private Color rankAColor;

	[SerializeField]
	private Color rankBColor;

	[SerializeField]
	private Color rankCColor;

	[SerializeField]
	private Color rankFColor;

	[Header("Timing")]
	[SerializeField]
	private float fadeInDuration;

	[SerializeField]
	private float stampDuration;

	[SerializeField]
	private float rowInterval;

	private readonly List<CanvasGroup> rows;

	private Action onContinue;

	private bool skipRequested;

	private bool canContinue;

	private Data shownData;

	private bool rowsOutdated;

	private void Awake()
	{
		if (continueButton != null)
		{
			Button button = continueButton;
			UnityAction call = OnClick;
			button.onClick.AddListener(call);
		}
		Action value = HandleLanguageChanged;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = HandleLanguageChanged;
		LanguageManager.OnLanguageChanged -= value;
	}

	public void Show(Data data, Action onContinue)
	{
		this.onContinue = onContinue;
		shownData = data;
		rowsOutdated = false;
		GameObject gameObject = base.gameObject;
		gameObject.SetActive(value: true);
		ApplyTexts(data);
		Font currentFont = LanguageManager.GetCurrentFont();
		BuildRows(data, currentFont);
		_003CShowRoutine_003Ed__41 obj = new _003CShowRoutine_003Ed__41(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		Coroutine coroutine = StartCoroutine(obj);
	}

	private void HandleLanguageChanged()
	{
		if (shownData == null)
		{
			return;
		}
		GameObject gameObject = base.gameObject;
		if (gameObject.activeInHierarchy)
		{
			ApplyTexts(shownData);
			if (!canContinue)
			{
				rowsOutdated = true;
				return;
			}
			Font currentFont = LanguageManager.GetCurrentFont();
			BuildRows(shownData, currentFont);
		}
	}

	private unsafe void ApplyTexts(Data data)
	{
		//IL_00ee: Expected Obj, but got I4
		//IL_0105: Unknown result type (might be due to invalid IL or missing references)
		//IL_010a: Expected Obj, but got Unknown
		//IL_030e: Expected VT, but got Ref
		//IL_0370: Expected VT, but got Ref
		Font currentFont = LanguageManager.GetCurrentFont();
		string text = LanguageManager.GetText("result_title");
		SetText(titleText, text, currentFont);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A739D]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		bool flag = !data.late;
		string key;
		if (!flag)
		{
			flag = data.reason == MassageEnding.EndReason.Rage;
			if (!flag)
			{
				flag = data.reason == MassageEnding.EndReason.EarlyFinish;
				if (!flag)
				{
					key = "result_reason_late";
					goto IL_037a;
				}
			}
		}
		object obj = data.reason - 1;
		if (!flag)
		{
			object obj2 = obj - 1;
			if (flag)
			{
				key = "result_reason_rage";
			}
			else
			{
				key = (((nint)obj2 == 1) ? "result_reason_early" : "result_reason_finished");
			}
		}
		else
		{
			key = "result_reason_timeup";
		}
		goto IL_037a;
		IL_037a:
		string text2 = LanguageManager.GetText(key);
		SetText(reasonText, text2, currentFont);
		string text3 = LanguageManager.GetText("result_continue");
		SetText(hintText, text3, currentFont);
		SetText(rankText, data.rank, currentFont);
		string text4 = LanguageManager.GetText("result_next_visit");
		SetText(nextVisitLabel, text4, currentFont);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A739C]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		string key2;
		if (data.nextVisitDays > 4)
		{
			if (data.nextVisitDays > 10)
			{
				if (data.nextVisitDays > 20)
				{
					bool flag2 = data.nextVisitDays <= 45;
					key2 = "result_visit_month";
					if (!flag2)
					{
						key2 = "result_visit_months";
					}
				}
				else
				{
					key2 = "result_visit_two_weeks";
				}
			}
			else
			{
				key2 = "result_visit_week";
			}
		}
		else
		{
			key2 = "result_visit_days";
		}
		string text5 = LanguageManager.GetText(key2);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		string value = string.Format(text5, arg);
		SetText(nextVisitText, value, currentFont);
		float r = default;
		if (nextVisitText != null)
		{
			Color rankColor = GetRankColor(data.rank);
			nextVisitText.color = (Color)(&r);
			r = rankColor.r;
		}
		if (rankText != null)
		{
			Color rankColor2 = GetRankColor(data.rank);
			rankText.color = (Color)(&r);
		}
	}

	private void OnClick()
	{
		if (!canContinue)
		{
			skipRequested = true;
			return;
		}
		canContinue = false;
		Action action = onContinue;
		if (onContinue != null)
		{
			IntPtr invoke_impl = ((Delegate)action).invoke_impl;
			IntPtr method = ((Delegate)action).method;
			IntPtr method_code = ((Delegate)action).method_code;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v28 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
		}
	}

	[IteratorStateMachine(typeof(_003CShowRoutine_003Ed__41))]
	private IEnumerator ShowRoutine()
	{
		_003CShowRoutine_003Ed__41 obj = new _003CShowRoutine_003Ed__41(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CShakeStamp_003Ed__42))]
	private IEnumerator ShakeStamp()
	{
		_003CShakeStamp_003Ed__42 obj = new _003CShakeStamp_003Ed__42(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private unsafe void BuildRows(Data data, Font font)
	{
		//IL_0049: Expected Obj, but got F4
		//IL_005d: Expected I, but got Obj
		//IL_0083: Expected Obj, but got F4
		//IL_0123: Expected I4, but got Obj
		//IL_0123: Expected Obj, but got I
		//IL_009a: Expected Obj, but got F4
		//IL_00b1: Expected I, but got Obj
		//IL_01c7: Expected VT, but got Ref
		//IL_01eb: Expected VT, but got Ref
		//IL_04e9: Expected VT, but got Ref
		//IL_0537: Expected VT, but got Ref
		//IL_0cac: Expected VT, but got Ref
		//IL_0e28: Expected Obj, but got I4
		//IL_0a4f: Expected VT, but got Ref
		//IL_063c: Expected VT, but got Ref
		//IL_0870: Expected VT, but got Ref
		//IL_0660: Expected VT, but got Ref
		//IL_09c8: Expected I4, but got Obj
		//IL_09c8: Expected VT, but got Ref
		//IL_0a97: Expected VT, but got Ref
		//IL_06be: Expected VT, but got I4
		//IL_06c7: Expected VT, but got I4
		//IL_08ea: Expected VT, but got I4
		//IL_0749: Expected VT, but got I4
		//IL_0752: Expected VT, but got I4
		//IL_0ea4: Expected I4, but got Obj
		//IL_0ea4: Expected VT, but got Ref
		//IL_0aba: Expected Obj, but got Ref
		//IL_0ade: Expected Obj, but got I
		//IL_0c0c: Expected VT, but got I
		//IL_0c6e: Expected VT, but got I
		bool flag = rows == null;
		ResultPanel resultPanel = this;
		float num2 = default;
		Font font2 = default;
		if (!flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			nint num = 0;
			List<object>.Enumerator enumerator = default;
			while (enumerator.MoveNext())
			{
				bool flag2 = (UnityEngine.Object)num2 != null;
				bool flag3 = !flag2;
				num = unchecked((nint)null);
				if (!flag3)
				{
					bool flag4 = num2 == 0f;
					UnityEngine.Object obj = (UnityEngine.Object)num2;
					if (flag4)
					{
						throw new NullReferenceException();
					}
					GameObject obj2 = ((Component)num2).gameObject;
					UnityEngine.Object.Destroy(obj2);
					num = unchecked((nint)null);
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			resultPanel = (ResultPanel)(object)rows;
			if (rows != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v146 @ rcx_v9 (ResultPanel)+1C]");
				_ = (nint)0 + (nint)1;
				((MonoBehaviour)resultPanel).m_CancellationTokenSource = null;
				if ((nint)((MonoBehaviour)resultPanel).m_CancellationTokenSource > 0)
				{
					Array.Clear((Array)(nint)((UnityEngine.Object)resultPanel).m_CachedPtr, 0, (int)((MonoBehaviour)resultPanel).m_CancellationTokenSource);
				}
				if (!(rowContainer != null))
				{
					return;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string text = $"{arg:0}%";
				if (data.scorePercent > 0f)
				{
				}
				bool flag5 = (object)this == null;
				resultPanel = (ResultPanel)(object)"{0:0}%";
				if (!flag5)
				{
					string text2 = LanguageManager.GetText("result_score");
					Color color = default;
					AddRowText(text2, text, (Color)(&color), font2);
					bool flag6 = data.actionsDone <= 0;
					float? num3 = (float?)(object)(&color);
					float num4 = num2;
					string text3 = text;
					if (!flag6)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg2 = default;
						object arg3 = default;
						string text4 = $"{arg2}/{arg3}";
						num4 = data.actionPoints;
						float? num5 = data.actionPoints;
						AddSubRow("result_actions", text4, num5, font2);
						num3 = num5;
						text3 = text4;
					}
					if (data.stiffRelieved > 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg4 = default;
						object arg5 = default;
						string text5 = $"{arg4}/{arg5}";
						num4 = data.stiffPoints;
						float? num5 = data.stiffPoints;
						AddSubRow("result_stiff", text5, num5, font2);
						num3 = num5;
						text3 = text5;
					}
					if (data.rageCount > 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg6 = default;
						string text6 = $"{arg6}";
						num4 = data.ragePoints;
						float? num5 = data.ragePoints;
						AddSubRow("result_rage", text6, num5, font2);
						num3 = num5;
						text3 = text6;
					}
					if (data.refusals > 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg7 = default;
						string count = $"{arg7}";
						num4 = data.refusalPoints;
						float? num5 = data.refusalPoints;
						AddSubRow("result_refusal", count, num5, font2);
					}
					AddSpacer();
					string text7 = AffectionText(data);
					float num6 = data.affectionAfter - data.affectionBefore;
					if (num6 > 0f || 0f > num6)
					{
					}
					string text8 = LanguageManager.GetText("result_affection");
					Color color2 = default;
					AddRowText(text8, text7, (Color)(&color2), font2);
					float? num7;
					string text9;
					if (data.smChoice != 0)
					{
						bool flag7 = data.smChoice == 2;
						num7 = (float?)(object)(&color2);
						text9 = text7;
						if (flag7)
						{
							goto IL_075f;
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					float value = data.sNow - data.sStart;
					string arg8 = Signed1(value);
					object arg9 = default;
					object arg10 = default;
					string text10 = $"{arg9:0.#} / {arg10:0}  ({arg8})";
					float num8 = data.sNow - data.sStart;
					if (num8 > 0f || 0f > num8)
					{
					}
					string text11 = LanguageManager.GetText("result_s");
					Color color3 = default;
					AddRowText(text11, text10, (Color)(&color3), font2);
					bool flag8 = data.requestsGiven <= 0;
					num7 = (float?)(object)(&color3);
					text9 = text10;
					if (!flag8)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg11 = default;
						object arg12 = default;
						string text12 = $"{arg11}/{arg12}";
						AddSubRow("result_request", text12, (float?)(object)0, font2);
						num7 = (float?)(object)0;
						text9 = text12;
					}
					if (data.tweetMood == 1 && data.tweetBonus > 0f)
					{
						string text13 = TweetBonusText(data.tweetBonus);
						AddSubRow("result_tweet_good", text13, (float?)(object)0, font2);
						num7 = (float?)(object)0;
						text9 = text13;
					}
					goto IL_075f;
				}
			}
		}
		goto IL_0cb6;
		IL_075f:
		if (data.smChoice != 1)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			float value2 = data.mNow - data.mStart;
			string arg13 = Signed1(value2);
			object arg14 = default;
			object arg15 = default;
			string value3 = $"{arg14:0.#} / {arg15:0}  ({arg13})";
			float num9 = data.mNow - data.mStart;
			if (num9 > 0f || 0f > num9)
			{
			}
			string text14 = LanguageManager.GetText("result_m");
			Color color4 = default;
			AddRowText(text14, value3, (Color)(&color4), font2);
			if (data.tweetMood == 2 && data.tweetBonus > 0f)
			{
				string count2 = TweetBonusText(data.tweetBonus);
				AddSubRow("result_tweet_bad", count2, (float?)(object)0, font2);
			}
		}
		if (data.smChoice == 0)
		{
			float num10 = data.sNow;
			if (!(data.sNow > data.mNow))
			{
				num10 = data.mNow;
			}
			if (!(num10 < 20f))
			{
				float num11 = data.sStart;
				if (!(data.sStart > data.mStart))
				{
					num11 = data.mStart;
				}
				bool flag9 = 20f < num11;
				float num12 = 20f - num11;
				bool flag10 = num12 == 0f;
				bool flag11 = !flag9;
				bool flag12 = !flag10;
				object obj3 = flag12 & flag11;
				if (obj3 != null)
				{
					string text15 = LanguageManager.GetText("result_route_ready");
					Color color5 = default;
					AddDetail(text15, (Color)(&color5), font, (TextAnchor)font2);
				}
			}
		}
		AddSpacer();
		List<LevelUp> levelUps = data.levelUps;
		if (data.levelUps != null)
		{
			if (levelUps._size == 0)
			{
				string text16 = LanguageManager.GetText("result_level_up");
				Color color6 = default;
				AddRowText(text16, "-", (Color)(&color6), font2);
				return;
			}
			string text17 = LanguageManager.GetText("result_level_up");
			List<object>.Enumerator enumerator2 = default;
			AddRowText(text17, "", (Color)(&enumerator2), font2);
			List<string> list = new List<string>();
			if (data.levelUps != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				Color color7 = (Color)(&enumerator2);
				nint num13 = 0;
				List<object>.Enumerator enumerator3 = default;
				object arg16 = default;
				object arg17 = default;
				Color color8 = default;
				while (true)
				{
					if (enumerator3.MoveNext())
					{
						bool flag13 = num2 == 0f;
						UnityEngine.Object obj = (UnityEngine.Object)(&enumerator3);
						if (!flag13)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v216 @ stack_-D8 (System.Single)+10]");
							string text18 = "part_" + (string)0;
							string text19 = LanguageManager.GetText(text18);
							bool flag14 = num2 == 0f;
							obj = (UnityEngine.Object)(object)text18;
							if (!flag14)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								string item = $"{text19}\u00a0Lv{arg16}→{arg17}";
								bool flag15 = list == null;
								obj = (UnityEngine.Object)(object)"{0}\u00a0Lv{1}→{2}";
								if (!flag15)
								{
									int version = list._version + 1;
									list._version = version;
									obj = (UnityEngine.Object)(object)list._items;
									num13 = list._size;
									if (list._items != null)
									{
										int size = list._size;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v626 @ rcx_v5 (UnityEngine.Object)+18]");
										if ((nint)size >= (nint)0)
										{
											((List<object>)(object)list).AddWithResize((object)item);
											color7 = (Color)0;
											num13 = 0;
											continue;
										}
										int size2 = list._size + 1;
										list._size = size2;
										int size3 = list._size;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v626 @ rcx_v5 (UnityEngine.Object)+18]");
										if ((nint)size3 >= (nint)0)
										{
											break;
										}
										color7 = (Color)0;
										continue;
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					((List<LevelUp>.Enumerator*)(&enumerator3))->Dispose();
					string value4 = string.Join("   ", list);
					AddDetail(value4, (Color)(&color8), font, (TextAnchor)font2);
					return;
				}
				throw new IndexOutOfRangeException();
			}
		}
		goto IL_0cb6;
		IL_0cb6:
		throw new NullReferenceException();
	}

	private static string TweetBonusText(float bonus)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7391]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		string arg = Signed1(bonus);
		object arg2 = default;
		return $"x{arg2:0.#}  ({arg})";
	}

	private static string AffectionText(Data data)
	{
		if (data != null)
		{
			int affectionLevel = MassageState.GetAffectionLevel(data.affectionBefore);
			int affectionLevel2 = MassageState.GetAffectionLevel(data.affectionAfter);
			string text;
			if (affectionLevel == affectionLevel2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				text = $"Lv.{arg}";
				object obj = null;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				object obj2 = default;
				text = $"Lv.{arg2} → Lv.{obj2}";
				object obj = obj2;
			}
			float num = data.affectionAfter - data.affectionBefore;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A739B]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text2;
			if (num > 0f)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg3 = default;
				text2 = $"+{arg3:0}";
			}
			else if (0f > num)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg4 = default;
				text2 = $"{arg4:0}";
			}
			else
			{
				text2 = "±0";
			}
			return text + "  (" + text2 + ")";
		}
		return (string)(object)new NullReferenceException();
	}

	private void AddSpacer()
	{
		//IL_0014: Expected VT, but got Obj
		//IL_003a: Expected VT, but got Obj
		//IL_00cd: Expected VT, but got Obj
		//IL_006d: Expected I, but got Obj
		//IL_007d: Expected Obj, but got I
		//IL_009e: Expected VT, but got Obj
		//IL_015b: Expected VT, but got Obj
		//IL_00fb: Expected I, but got Obj
		//IL_010b: Expected Obj, but got I
		//IL_021f: Expected VT, but got Obj
		//IL_0189: Expected I, but got Obj
		//IL_0199: Expected Obj, but got I
		//IL_0263: Expected VT, but got Obj
		//IL_02b6: Expected Obj, but got I
		//IL_02be: Expected VT, but got Obj
		//IL_02e3: Expected I, but got Obj
		//IL_02f3: Expected Obj, but got I
		//IL_0342: Expected Obj, but got I
		//IL_034a: Expected VT, but got Obj
		//IL_0392: Expected VT, but got I4
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v191 @ rdx_v34 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v400 @ rdx_v32 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v483 @ rdx_v30 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj6 = default;
					throw obj6;
				}
			}
			array[2] = typeFromHandle3;
			GameObject gameObject = new GameObject("Spacer", array);
			bool flag5 = (object)gameObject == null;
			Type[] array2 = array;
			CanvasGroup canvasGroup = null;
			text = "Spacer";
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag5)
			{
				Transform transform = gameObject.transform;
				bool flag6 = (object)transform == null;
				array2 = array;
				canvasGroup = null;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag6)
				{
					transform.SetParent(rowContainer, worldPositionStays: false);
					LayoutElement component = gameObject.GetComponent<LayoutElement>();
					bool flag7 = (object)component == null;
					array2 = null;
					canvasGroup = null;
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag7)
					{
						component.minHeight = groupSpacing;
						nint num4 = (nint)component;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v509 @ r8_v10 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
						array2 = (Type[])0;
						component.preferredHeight = groupSpacing;
						List<object> list = (List<object>)(object)rows;
						CanvasGroup component2 = gameObject.GetComponent<CanvasGroup>();
						bool flag8 = rows == null;
						float num5 = groupSpacing;
						canvasGroup = component2;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag8)
						{
							int version = list._version + 1;
							list._version = version;
							text = (string)(object)list._items;
							runtimeTypeHandle = (RuntimeTypeHandle)list._size;
							bool flag9 = list._items == null;
							num5 = groupSpacing;
							canvasGroup = component2;
							if (!flag9)
							{
								int size = list._size;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v324 @ rdx_v8 (System.String)+18]");
								if ((nint)size >= (nint)0)
								{
									((List<object>)(object)rows).AddWithResize((object)component2);
									return;
								}
								int size2 = list._size + 1;
								list._size = size2;
								return;
							}
						}
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private void AddSubRow(string labelKey, string count, float? points, Font font)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_00ed: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_018b: Expected VT, but got Obj
		//IL_011b: Expected I, but got Obj
		//IL_012b: Expected Obj, but got I
		//IL_0252: Expected VT, but got I4
		//IL_0263: Expected VT, but got Obj
		//IL_01b9: Expected I, but got Obj
		//IL_01c9: Expected Obj, but got I
		//IL_029e: Expected VT, but got I4
		//IL_02ab: Expected VT, but got Obj
		//IL_02fc: Expected VT, but got I4
		//IL_0302: Expected Obj, but got I
		//IL_030a: Expected VT, but got Obj
		//IL_03b9: Expected VT, but got Obj
		//IL_03c6: Expected VT, but got Obj
		//IL_03fa: Invalid comparison between VT and I4
		//IL_07e9: Expected VT, but got Obj
		//IL_07f6: Expected VT, but got Obj
		//IL_05b0: Expected VT, but got Obj
		//IL_05b6: Expected Obj, but got I
		//IL_05be: Expected VT, but got Obj
		//IL_05f9: Expected VT, but got Obj
		//IL_0606: Expected Obj, but got I4
		//IL_0631: Expected VT, but got Obj
		//IL_0773: Invalid comparison between VT and I4
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = count;
		float? num = points;
		string text2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v286 @ rdx_v52 (Il2CppClass<System.Type[]>)+40]");
				text2 = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				text = count;
				num = points;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
			if ((object)typeFromHandle2 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v576 @ rdx_v50 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				text = count;
				num = points;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
			if ((object)typeFromHandle3 != null)
			{
				nint num4 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v684 @ rdx_v48 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				text = count;
				num = points;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj6 = default;
					throw obj6;
				}
			}
			array[2] = typeFromHandle3;
			GameObject gameObject = new GameObject("SubRow", array);
			bool flag5 = (object)gameObject == null;
			text = (string)(object)array;
			num = (float?)(object)0;
			text2 = "SubRow";
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag5)
			{
				Transform transform = gameObject.transform;
				bool flag6 = (object)transform == null;
				text = (string)(object)array;
				num = (float?)(object)0;
				text2 = null;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag6)
				{
					transform.SetParent(rowContainer, worldPositionStays: false);
					LayoutElement component = gameObject.GetComponent<LayoutElement>();
					bool flag7 = (object)component == null;
					text = null;
					num = (float?)(object)0;
					text2 = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag7)
					{
						component.minHeight = subRowHeight;
						component.preferredHeight = subRowHeight;
						Transform transform2 = gameObject.transform;
						string text3 = LanguageManager.GetText(labelKey);
						string text4 = "    " + text3;
						TextAnchor alignment = default;
						Color color = default;
						Font font2 = default;
						Text text5 = CreateRowText(transform2, "Label", text4, alignment, color, font2);
						bool flag8 = (object)text5 == null;
						float num5 = subRowHeight;
						text = "Label";
						num = (float?)(object)text4;
						text2 = (string)(object)transform2;
						runtimeTypeHandle = (RuntimeTypeHandle)this;
						if (!flag8)
						{
							int fontSize = rowFontSize - 6;
							text5.fontSize = fontSize;
							bool flag9 = points == (object)0;
							string text6 = count;
							if (!flag9)
							{
								float? num6 = default;
								float value = num6.Value;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7399]");
								if ((nint)0 == 0)
								{
									_ = 1;
								}
								string text7;
								if (value > 0f)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
									object arg = default;
									text7 = $"+{arg:0}";
								}
								else if (0f > value)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
									object arg2 = default;
									text7 = $"-{arg2:0}";
								}
								else
								{
									text7 = "0";
								}
								string text8 = count + "    " + text7;
								bool flag10 = num6 == (object)0;
								text6 = text8;
								if (!flag10)
								{
									value = num6.Value;
									if (value > 0f)
									{
										text6 = text8;
									}
									else
									{
										value = num6.Value;
										bool flag11 = !(0f > value);
										text6 = text8;
										if (!flag11)
										{
											text6 = text8;
										}
									}
								}
							}
							Transform transform3 = gameObject.transform;
							Text text9 = CreateRowText(transform3, "Value", text6, alignment, color, font2);
							bool flag12 = (object)text9 == null;
							num5 = subRowHeight;
							text = "Value";
							num = (float?)(object)text6;
							text2 = (string)(object)transform3;
							runtimeTypeHandle = (RuntimeTypeHandle)this;
							if (!flag12)
							{
								int fontSize2 = rowFontSize - 6;
								text9.fontSize = fontSize2;
								List<object> list = (List<object>)(object)rows;
								CanvasGroup component2 = gameObject.GetComponent<CanvasGroup>();
								bool flag13 = rows == null;
								num5 = subRowHeight;
								text = null;
								num = (float?)(object)component2;
								text2 = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag13)
								{
									int version = list._version + 1;
									list._version = version;
									runtimeTypeHandle = (RuntimeTypeHandle)list._items;
									text2 = (string)list._size;
									bool flag14 = list._items == null;
									num5 = subRowHeight;
									text = null;
									num = (float?)(object)component2;
									if (!flag14)
									{
										int size = list._size;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v470 @ rcx_v10 (System.RuntimeTypeHandle)+18]");
										if ((nint)size >= (nint)0)
										{
											((List<object>)(object)rows).AddWithResize((object)component2);
											return;
										}
										int size2 = list._size + 1;
										list._size = size2;
										return;
									}
								}
							}
						}
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private unsafe void AddDetail(string value, Color color, Font font, TextAnchor alignment)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_00ed: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_018b: Expected VT, but got Obj
		//IL_011b: Expected I, but got Obj
		//IL_012b: Expected Obj, but got I
		//IL_0249: Expected VT, but got Obj
		//IL_025f: Expected VT, but got Obj
		//IL_01b9: Expected I, but got Obj
		//IL_01c9: Expected Obj, but got I
		//IL_0291: Expected VT, but got Obj
		//IL_02a3: Expected VT, but got Obj
		//IL_02f3: Expected VT, but got I4
		//IL_0300: Expected VT, but got Obj
		//IL_03bd: Expected VT, but got I4
		//IL_03cc: Expected VT, but got Obj
		//IL_035e: Expected VT, but got I4
		//IL_0372: Expected VT, but got Obj
		//IL_041f: Expected VT, but got Ref
		//IL_0398: Expected VT, but got I4
		//IL_03a7: Expected VT, but got Obj
		//IL_0469: Expected I, but got Obj
		//IL_0479: Expected VT, but got I
		//IL_04c5: Expected Obj, but got I
		//IL_04cd: Expected VT, but got Obj
		//IL_0515: Expected VT, but got I4
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Color color2 = color;
		Font font2 = font;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v220 @ rdx_v46 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				color2 = color;
				font2 = font;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v443 @ rdx_v44 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				color2 = color;
				font2 = font;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v528 @ rdx_v42 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				color2 = color;
				font2 = font;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj6 = default;
					throw obj6;
				}
			}
			array[2] = typeFromHandle3;
			GameObject gameObject = new GameObject("Detail", array);
			bool flag5 = (object)gameObject == null;
			color2 = (Color)array;
			font2 = null;
			text = "Detail";
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag5)
			{
				Transform transform = gameObject.transform;
				bool flag6 = (object)transform == null;
				color2 = (Color)array;
				font2 = null;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag6)
				{
					transform.SetParent(rowContainer, worldPositionStays: false);
					Text component = gameObject.GetComponent<Text>();
					bool flag7 = font == null;
					color2 = (Color)0;
					text = null;
					runtimeTypeHandle = (RuntimeTypeHandle)font;
					Font font3 = font;
					if (flag7)
					{
						if (hintText != null)
						{
							bool flag8 = (object)hintText == null;
							color2 = (Color)0;
							font2 = null;
							text = null;
							runtimeTypeHandle = (RuntimeTypeHandle)hintText;
							if (flag8)
							{
								goto IL_05b5;
							}
							Font font4 = hintText.font;
							color2 = (Color)0;
							text = null;
							runtimeTypeHandle = (RuntimeTypeHandle)hintText;
							font3 = font4;
						}
						else
						{
							color2 = (Color)0;
							text = null;
							runtimeTypeHandle = (RuntimeTypeHandle)hintText;
							font3 = null;
						}
					}
					bool flag9 = (object)component == null;
					font2 = null;
					if (!flag9)
					{
						component.font = font3;
						int fontSize = rowFontSize - 4;
						component.fontSize = fontSize;
						TextAnchor alignment2 = default;
						component.alignment = alignment2;
						object obj7 = default;
						component.color = (Color)(&obj7);
						component.lineSpacing = 1.15f;
						component.raycastTarget = false;
						component.horizontalOverflow = HorizontalWrapMode.Wrap;
						component.verticalOverflow = VerticalWrapMode.Overflow;
						nint num4 = (nint)component;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v649 @ r8_v20 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
						color2 = (Color)0;
						component.text = value;
						List<object> list = (List<object>)(object)rows;
						CanvasGroup component2 = gameObject.GetComponent<CanvasGroup>();
						bool flag10 = rows == null;
						float num5 = 1.15f;
						font2 = (Font)(object)component2;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag10)
						{
							int version = list._version + 1;
							list._version = version;
							text = (string)(object)list._items;
							runtimeTypeHandle = (RuntimeTypeHandle)list._size;
							bool flag11 = list._items == null;
							num5 = 1.15f;
							font2 = (Font)(object)component2;
							if (!flag11)
							{
								int size = list._size;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v357 @ rdx_v8 (System.String)+18]");
								if ((nint)size >= (nint)0)
								{
									((List<object>)(object)rows).AddWithResize((object)component2);
									return;
								}
								int size2 = list._size + 1;
								list._size = size2;
								return;
							}
						}
					}
				}
			}
		}
		goto IL_05b5;
		IL_05b5:
		throw new NullReferenceException();
	}

	private unsafe void AddRow(string labelKey, string value, Color color, Font font)
	{
		//IL_0028: Expected VT, but got Ref
		string text = LanguageManager.GetText(labelKey);
		object obj = default;
		Font font2 = default;
		AddRowText(text, value, (Color)(&obj), font2);
	}

	private void AddRowText(string label, string value, Color color, Font font)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_00ed: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_018b: Expected VT, but got Obj
		//IL_011b: Expected I, but got Obj
		//IL_012b: Expected Obj, but got I
		//IL_0252: Expected VT, but got I4
		//IL_0263: Expected VT, but got Obj
		//IL_01b9: Expected I, but got Obj
		//IL_01c9: Expected Obj, but got I
		//IL_029e: Expected VT, but got I4
		//IL_02ab: Expected VT, but got Obj
		//IL_02fc: Expected VT, but got I4
		//IL_0302: Expected Obj, but got I
		//IL_030a: Expected VT, but got Obj
		//IL_03d9: Expected VT, but got Obj
		//IL_03df: Expected Obj, but got I
		//IL_03e7: Expected VT, but got Obj
		//IL_042f: Expected VT, but got I4
		//IL_0454: Expected VT, but got Obj
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = value;
		Color color2 = color;
		string text2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v213 @ rdx_v38 (Il2CppClass<System.Type[]>)+40]");
				text2 = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				text = value;
				color2 = color;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v457 @ rdx_v36 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				text = value;
				color2 = color;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v545 @ rdx_v34 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				text = value;
				color2 = color;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj6 = default;
					throw obj6;
				}
			}
			array[2] = typeFromHandle3;
			GameObject gameObject = new GameObject("Row", array);
			bool flag5 = (object)gameObject == null;
			text = (string)(object)array;
			color2 = (Color)0;
			text2 = "Row";
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag5)
			{
				Transform transform = gameObject.transform;
				bool flag6 = (object)transform == null;
				text = (string)(object)array;
				color2 = (Color)0;
				text2 = null;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag6)
				{
					transform.SetParent(rowContainer, worldPositionStays: false);
					LayoutElement component = gameObject.GetComponent<LayoutElement>();
					bool flag7 = (object)component == null;
					text = null;
					color2 = (Color)0;
					text2 = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag7)
					{
						component.preferredHeight = rowHeight;
						component.minHeight = rowHeight;
						Transform parent = gameObject.transform;
						TextAnchor alignment = default;
						Color color3 = default;
						Font font2 = default;
						Text text3 = CreateRowText(parent, "Label", label, alignment, color3, font2);
						Transform parent2 = gameObject.transform;
						Text text4 = CreateRowText(parent2, "Value", value, alignment, color3, font2);
						List<object> list = (List<object>)(object)rows;
						CanvasGroup component2 = gameObject.GetComponent<CanvasGroup>();
						bool flag8 = rows == null;
						text = "Value";
						color2 = (Color)component2;
						text2 = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag8)
						{
							int version = list._version + 1;
							list._version = version;
							text2 = (string)(object)list._items;
							runtimeTypeHandle = (RuntimeTypeHandle)list._size;
							bool flag9 = list._items == null;
							text = "Value";
							color2 = (Color)component2;
							if (!flag9)
							{
								int size = list._size;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v360 @ rdx_v8 (System.String)+18]");
								if ((nint)size >= (nint)0)
								{
									((List<object>)(object)rows).AddWithResize((object)component2);
									return;
								}
								int size2 = list._size + 1;
								list._size = size2;
								return;
							}
						}
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private unsafe Text CreateRowText(Transform parent, string name, string value, TextAnchor alignment, Color color, Font font)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_010f: Expected VT, but got Obj
		//IL_013d: Expected I, but got Obj
		//IL_014d: Expected Obj, but got I
		//IL_0203: Expected VT, but got Obj
		//IL_0247: Expected VT, but got Obj
		//IL_050e: Expected I, but got Obj
		//IL_052e: Expected Obj, but got I
		//IL_055d: Expected VT, but got I
		//IL_04f2: Expected I, but got Obj
		//IL_059d: Expected I, but got Obj
		//IL_05bd: Expected Obj, but got I
		//IL_0316: Expected VT, but got Obj
		//IL_03db: Expected VT, but got Obj
		//IL_0384: Expected VT, but got Obj
		//IL_041b: Expected VT, but got Ref
		//IL_03bd: Expected VT, but got Obj
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = name;
		string text2 = value;
		string text3 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_044e;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v215 @ rdx_v40 (Il2CppClass<System.Type[]>)+40]");
			text3 = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			bool flag2 = obj == null;
			text = name;
			text2 = value;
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v407 @ rdx_v38 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				text = name;
				text2 = value;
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
				text = (string)(object)array;
				text2 = null;
				text3 = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					text = (string)(object)array;
					text2 = null;
					text3 = null;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						transform.SetParent(parent, worldPositionStays: false);
						Transform transform2 = gameObject.transform;
						bool flag6 = (object)transform2 == null;
						RectTransform rectTransform = null;
						if (!flag6)
						{
							bool flag7 = (object)transform2.GetType() != typeof(RectTransform);
							Transform transform3 = null;
							if (!flag7)
							{
								transform3 = transform2;
							}
							bool flag8 = (object)transform3 == null;
							rectTransform = (RectTransform)transform3;
							text = null;
							text2 = null;
							nint num3 = (nint)typeof(RectTransform);
							if (flag8)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
								goto IL_0493;
							}
						}
						nint num4 = (nint)typeof(Vector2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v139 @ rax_v28 (Il2CppClass<UnityEngine.Vector2>)+B8]");
						nint num5 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v145 @ rcx_v24 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
						object obj5 = 0;
						bool flag9 = (object)rectTransform == null;
						text = null;
						text2 = null;
						text3 = (string)(object)typeof(RectTransform);
						runtimeTypeHandle = (RuntimeTypeHandle)num5;
						if (!flag9)
						{
							Vector2 vector = default;
							rectTransform.anchorMin = vector;
							rectTransform.anchorMax = vector;
							rectTransform.offsetMin = vector;
							nint num6 = (nint)typeof(Vector2);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rax_v37 (Il2CppClass<UnityEngine.Vector2>)+B8]");
							nint num7 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v619 @ rdx_v24 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
							obj5 = 0;
							rectTransform.offsetMax = vector;
							Text component = gameObject.GetComponent<Text>();
							UnityEngine.Object obj6 = default;
							bool flag10 = obj6 == null;
							text = null;
							text3 = null;
							UnityEngine.Object font2 = obj6;
							runtimeTypeHandle = (RuntimeTypeHandle)obj6;
							Vector2 vector2;
							if (flag10)
							{
								if (hintText != null)
								{
									bool flag11 = (object)hintText == null;
									vector2 = vector;
									text = null;
									text2 = null;
									text3 = null;
									runtimeTypeHandle = (RuntimeTypeHandle)hintText;
									if (flag11)
									{
										goto IL_044e;
									}
									Font font3 = hintText.font;
									text = null;
									text3 = null;
									font2 = font3;
									runtimeTypeHandle = (RuntimeTypeHandle)hintText;
								}
								else
								{
									text = null;
									text3 = null;
									font2 = null;
									runtimeTypeHandle = (RuntimeTypeHandle)hintText;
								}
							}
							bool flag12 = (object)component == null;
							vector2 = vector;
							text2 = null;
							if (!flag12)
							{
								component.font = (Font)font2;
								component.fontSize = rowFontSize;
								TextAnchor alignment2 = default;
								component.alignment = alignment2;
								object obj7 = default;
								component.color = (Color)(&obj7);
								component.raycastTarget = false;
								component.horizontalOverflow = HorizontalWrapMode.Overflow;
								component.text = value;
								return component;
							}
						}
					}
				}
				goto IL_044e;
			}
		}
		goto IL_0493;
		IL_0493:
		return (Text)(object)new IndexOutOfRangeException();
		IL_044e:
		throw new NullReferenceException();
	}

	private static string SignedPoints(float value)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7399]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (value > 0f)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			return $"+{arg:0}";
		}
		if (0f > value)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			return $"-{arg2:0}";
		}
		return "0";
	}

	private static string Signed1(float value)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A739A]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (value > 0.001f)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			return $"+{arg:0.#}";
		}
		if (-0.001f > value)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			return $"{arg2:0.#}";
		}
		return "±0";
	}

	private static string Signed(float value)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A739B]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (value > 0f)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			return $"+{arg:0}";
		}
		if (0f > value)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			return $"{arg2:0}";
		}
		return "±0";
	}

	private unsafe Color GainColor(float value)
	{
		//IL_0079: Expected F4, but got VT
		//IL_0074: Expected native int or pointer, but got VT
		//IL_0030: Expected F4, but got VT
		//IL_002b: Expected native int or pointer, but got VT
		//IL_0065: Expected F4, but got VT
		//IL_0060: Expected native int or pointer, but got VT
		Color color = default;
		if (value > 0f)
		{
			((Color*)(nint)color)->r = (float)gainColor;
			return color;
		}
		if (0f > value)
		{
			((Color*)(nint)color)->r = (float)lossColor;
			return color;
		}
		((Color*)(nint)color)->r = (float)valueColor;
		return color;
	}

	private static string GetVisitKey(int days)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A739C]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (days > 4)
		{
			if (days > 10)
			{
				if (days > 20)
				{
					bool flag = days <= 45;
					string result = "result_visit_month";
					if (!flag)
					{
						result = "result_visit_months";
					}
					return result;
				}
				return "result_visit_two_weeks";
			}
			return "result_visit_week";
		}
		return "result_visit_days";
	}

	private static string GetReasonKey(Data data)
	{
		//IL_00b2: Expected Obj, but got I4
		//IL_00c9: Unknown result type (might be due to invalid IL or missing references)
		//IL_00ce: Expected Obj, but got Unknown
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A739D]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (data != null)
		{
			bool flag = !data.late;
			if (!flag)
			{
				flag = data.reason == MassageEnding.EndReason.Rage;
				if (!flag)
				{
					flag = data.reason == MassageEnding.EndReason.EarlyFinish;
					if (!flag)
					{
						return "result_reason_late";
					}
				}
			}
			object obj = data.reason - 1;
			if (!flag)
			{
				object obj2 = obj - 1;
				if (!flag)
				{
					if ((nint)obj2 != 1)
					{
						return "result_reason_finished";
					}
					return "result_reason_early";
				}
				return "result_reason_rage";
			}
			return "result_reason_timeup";
		}
		return (string)(object)new NullReferenceException();
	}

	private unsafe Color GetRankColor(string rank)
	{
		//IL_0137: Expected F4, but got VT
		//IL_0132: Expected native int or pointer, but got VT
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A739E]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		Color color = default;
		((Color*)(nint)color)->r = (float)(rank switch
		{
			"S" => rankSColor, 
			"A" => rankAColor, 
			"B" => rankBColor, 
			"C" => rankCColor, 
			_ => rankFColor, 
		});
		return color;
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

	public ResultPanel()
	{
		_ = 4289246921L;
		rowFontSize = 30;
		rowHeight = 46f;
		subRowHeight = 34f;
		groupSpacing = 14f;
		_ = 4290304756L;
		Color color = default;
		labelColor = color;
		_ = 4285253887L;
		valueColor = color;
		_ = 4284700389L;
		gainColor = color;
		_ = 4285257215L;
		lossColor = color;
		_ = 4289826815L;
		rankSColor = color;
		_ = 4294955919L;
		rankAColor = color;
		_ = 4288726200L;
		rankBColor = color;
		_ = 4284700389L;
		rankCColor = color;
		fadeInDuration = 0.4f;
		stampDuration = 0.25f;
		rowInterval = 0.12f;
		rankFColor = color;
		List<CanvasGroup> list = new List<CanvasGroup>();
		rows = list;
	}
}
