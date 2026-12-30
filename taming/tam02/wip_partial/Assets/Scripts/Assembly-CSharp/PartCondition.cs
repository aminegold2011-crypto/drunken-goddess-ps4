using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

public class PartCondition : MonoBehaviour
{
	public enum State
	{
		Normal = 0,
		Stiff = 1,
		Pain = 2
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass55_0
	{
		public string part;

		internal bool _003CSaveNeglect_003Eb__0(PartNeglect n)
		{
			//IL_0048: Expected I4, but got Obj
			if (n != null)
			{
				return n.part == part;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass56_0
	{
		public PlayerData player;

		public Dictionary<string, float> tieBreak;

		internal int _003CPickStiffParts_003Eb__0(string a, string b)
		{
			//IL_00b2: Expected I4, but got Obj
			int neglect = GetNeglect(player, b);
			int neglect2 = GetNeglect(player, a);
			int num2 = default;
			int num = num2.CompareTo(neglect2);
			if (num == 0)
			{
				if (tieBreak != null)
				{
					float num3 = ((Dictionary<object, float>)(object)tieBreak)[(object)a];
					if (tieBreak != null)
					{
						float value = ((Dictionary<object, float>)(object)tieBreak)[(object)b];
						float num4 = default;
						num = num4.CompareTo(value);
						goto IL_009f;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (int)ex;
			}
			goto IL_009f;
			IL_009f:
			return num;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass59_0
	{
		public string part;

		internal bool _003CGetNeglect_003Eb__0(PartNeglect n)
		{
			//IL_0048: Expected I4, but got Obj
			if (n != null)
			{
				return n.part == part;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003CPainLineRoutine_003Ed__52 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		private RageReaction _003Crage_003E5__2;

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
		public _003CPainLineRoutine_003Ed__52(int _003C_003E1__state)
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
			//IL_0426: Expected I4, but got I8
			//IL_008a: Expected F4, but got I
			//IL_009b: Invalid comparison between I and F4
			//IL_00bb: Expected Obj, but got I4
			//IL_00c4: Expected Obj, but got I4
			//IL_012f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0134: Expected Obj, but got Unknown
			//IL_013e: Expected Obj, but got I4
			//IL_0147: Expected Obj, but got I4
			//IL_0150: Expected Obj, but got I4
			//IL_030f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0314: Expected I4, but got Unknown
			//IL_04f7: Expected I4, but got Obj
			//IL_0242: Invalid comparison between F4 and I
			//IL_026f: Expected F4, but got I
			//IL_0299: Expected Obj, but got I
			//IL_02d5: Expected Obj, but got I
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Crage_003E5__2 = RageReaction.Instance;
				if (_003Crage_003E5__2 != null)
				{
					RageReaction rageReaction = _003Crage_003E5__2;
					if (!rageReaction.IsPlaying)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v19+1C]");
						float num = 0f;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v19+1C]");
						if (0f < 100f)
						{
							object obj = 0;
							object obj2 = 0;
							object arg = default;
							object arg2 = default;
							while (true)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								string key = $"pain_line_{arg}";
								string text = LanguageManager.GetText(key);
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								string text2 = $"pain_line_{arg2}";
								if (!(text != text2))
								{
									break;
								}
								obj++;
								object obj3 = 1;
								object obj4 = 1;
								obj2 = 0;
							}
							if (obj != null)
							{
								if (PainFlash.s_instance == null)
								{
									PainFlash s_instance = PainFlash.Create();
									PainFlash.s_instance = s_instance;
								}
								if (PainFlash.s_instance != null)
								{
									Behaviour s_instance2 = PainFlash.s_instance;
									if ((object)PainFlash.s_instance == null)
									{
										goto IL_04e9;
									}
									if (PainFlash.s_instance.isActiveAndEnabled)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v346 @ rdi_v10 (UnityEngine.Behaviour)+20]");
										bool flag = 1f > 0f;
										num = 1f;
										if (!flag)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v346 @ rdi_v10 (UnityEngine.Behaviour)+20]");
											num = 0f;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v346 @ rdi_v10 (UnityEngine.Behaviour)+40]");
										if ((nint)0 == 0)
										{
											goto IL_04e9;
										}
										float pixelsPerUnitMultiplier = 64f / num;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v346 @ rdi_v10 (UnityEngine.Behaviour)+40]");
										((Image)0).pixelsPerUnitMultiplier = pixelsPerUnitMultiplier;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v346 @ rdi_v10 (UnityEngine.Behaviour)+48]");
										if ((nint)0 != 0)
										{
											PainFlash s_instance3 = PainFlash.s_instance;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v346 @ rdi_v10 (UnityEngine.Behaviour)+48]");
											s_instance3.StopCoroutine((Coroutine)0);
										}
										PainFlash._003CRun_003Ed__12 routine = new PainFlash._003CRun_003Ed__12(0)
										{
											_003C_003E1__state = 0,
											_003C_003E4__this = PainFlash.s_instance
										};
										Coroutine coroutine = PainFlash.s_instance.StartCoroutine(routine);
									}
								}
								RageReaction rageReaction2 = _003Crage_003E5__2;
								int maxExclusive = obj + 1;
								int num2 = UnityEngine.Random.Range(1, maxExclusive);
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								object arg3 = default;
								string key2 = $"pain_line_{arg3}";
								string text3 = LanguageManager.GetText(key2);
								if ((object)_003Crage_003E5__2 != null)
								{
									_003Crage_003E5__2.ShowLineText(rageReaction2.arinText, text3);
									if ((object)_003Crage_003E5__2 != null)
									{
										RageReaction._003CWaitLine_003Ed__76 obj5 = new RageReaction._003CWaitLine_003Ed__76(0);
										if (obj5 != null)
										{
											obj5._003C_003E4__this = _003Crage_003E5__2;
											_003C_003E2__current = obj5;
											_003C_003E1__state = 1;
											return true;
										}
									}
								}
								goto IL_04e9;
							}
						}
					}
				}
			}
			else if (_003C_003E1__state == 1)
			{
				RageReaction rageReaction3 = _003Crage_003E5__2;
				_003C_003E1__state = -1;
				if (!rageReaction3.IsPlaying)
				{
					rageReaction3.ClearLine(rageReaction3.playerText, false);
					rageReaction3.ClearLine(rageReaction3.arinText, false);
				}
			}
			return false;
			IL_04e9:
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
	private static Action<string> m_OnChanged;

	[Header("Stiffness")]
	[Tooltip("Stiff parts per pose (a part shared by several poses counts in each of them)")]
	[SerializeField]
	private int stiffPerPoseMin = 1;

	[SerializeField]
	private int stiffPerPoseMax = 2;

	[Tooltip("Massages needed on a stiff part to relieve it (rejected actions don't count)")]
	[SerializeField]
	private int relieveCount = 10;

	[SerializeField]
	private float stiffRelaxationMultiplier = 1.5f;

	[SerializeField]
	private float stiffArousalMultiplier = 0.5f;

	[Header("Pain")]
	[Tooltip("Same action score at which the part starts to hurt (+1 for the same action, -1 to every other action's score)")]
	[SerializeField]
	private int painScoreAt = 4;

	[Tooltip("Game-clock minutes of pain for score 4, 5, 6+. Touching a hurting part also bumps the remaining time to the next step")]
	[SerializeField]
	private float[] painMinutes = new float[3] { 3f, 5f, 10f };

	[Tooltip("Relaxation change when massaging a part that already hurts (relaxation gains are dropped, losses are added on top)")]
	[SerializeField]
	private float painRelaxationOffset = -5f;

	[Tooltip("Relaxation change of the action that makes a part start hurting (relaxation gains are dropped, losses are added on top)")]
	[SerializeField]
	private float painStartRelaxation = -10f;

	[SerializeField]
	private float painArousalMultiplier = 0.5f;

	[Tooltip("M gained the first time each part starts hurting in a session (not on the S route)")]
	[SerializeField]
	private float mGainOnPain = 0.5f;

	private readonly Dictionary<string, int> stiffLeft = new Dictionary<string, int>();

	private readonly Dictionary<string, float> painUntil = new Dictionary<string, float>();

	private readonly Dictionary<string, int> actionScores = new Dictionary<string, int>();

	private readonly HashSet<string> massagedParts = (HashSet<string>)(object)new HashSet<object>();

	private readonly HashSet<string> painedOnce = (HashSet<string>)(object)new HashSet<object>();

	private readonly List<string> stiffOrder = new List<string>();

	private readonly List<string> expired = new List<string>();

	public static PartCondition Instance { get; private set; }

	private static MassageState Session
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

	public bool AnyInPain
	{
		get
		{
			//IL_0094: Expected I4, but got Obj
			if (painUntil != null)
			{
				int count = painUntil.Count;
				int num = count ^ count;
				int num2 = count & num;
				bool flag = num2 < 0;
				bool flag2 = count < 0;
				bool flag3 = count == 0;
				bool flag4 = flag2 == flag;
				bool flag5 = !flag3;
				return flag5 & flag4;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public bool PainStartedThisAction { get; private set; }

	public bool PainContinuedThisAction { get; private set; }

	public static event Action<string> OnChanged
	{
		[CompilerGenerated]
		add
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0050: Expected I, but got Obj
			//IL_0066: Expected Obj, but got I
			Delegate obj = PartCondition.m_OnChanged;
			object obj4 = default;
			Delegate obj6 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, value);
				if ((object)obj2 == null)
				{
					object obj3 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag = obj4 == null;
					object obj3 = obj4;
					if (flag)
					{
						break;
					}
				}
				nint num = (nint)typeof(PartCondition);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v6 (Il2CppClass<PartCondition>)+B8]");
				object obj5 = (nint)0 + (nint)8;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj6 != obj;
				obj = obj6;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
		[CompilerGenerated]
		remove
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0050: Expected I, but got Obj
			//IL_0066: Expected Obj, but got I
			Delegate obj = PartCondition.m_OnChanged;
			object obj4 = default;
			Delegate obj6 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				if ((object)obj2 == null)
				{
					object obj3 = 0;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag = obj4 == null;
					object obj3 = obj4;
					if (flag)
					{
						break;
					}
				}
				nint num = (nint)typeof(PartCondition);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v120 @ rax_v6 (Il2CppClass<PartCondition>)+B8]");
				object obj5 = (nint)0 + (nint)8;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj6 != obj;
				obj = obj6;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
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
		if (!SRouteMassage.IsOn && !MRouteMassage.IsOn)
		{
			PickStiffParts();
		}
	}

	private unsafe void Update()
	{
		//IL_00f9: Invalid comparison between Obj and F4
		if (painUntil.Count == 0)
		{
			return;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		List<string> list = expired;
		int version = list._version + 1;
		list._version = version;
		list._size = 0;
		if (list._size > 0)
		{
			Array.Clear(list._items, 0, list._size);
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
		Dictionary<object, float>.Enumerator enumerator = default;
		object obj = default;
		string text = default;
		List<object>.Enumerator enumerator2 = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)massageState.time))
				{
					if (expired == null)
					{
						break;
					}
					expired.Add(text);
				}
				continue;
			}
			((Dictionary<string, float>.Enumerator*)(&enumerator))->Dispose();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			while (true)
			{
				if (enumerator2.MoveNext())
				{
					if (painUntil == null)
					{
						break;
					}
					bool flag = painUntil.Remove(text);
					Action<string> onChanged = PartCondition.m_OnChanged;
					if (PartCondition.m_OnChanged != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v431.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
					continue;
				}
				((List<string>.Enumerator*)(&enumerator2))->Dispose();
				return;
			}
			throw new NullReferenceException();
		}
		throw new NullReferenceException();
	}

	public bool IsStiff(string part)
	{
		//IL_0050: Expected I4, but got Obj
		if (part == null)
		{
			return false;
		}
		if (stiffLeft != null)
		{
			return stiffLeft.ContainsKey(part);
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	public bool IsInPain(string part)
	{
		//IL_0050: Expected I4, but got Obj
		if (part == null)
		{
			return false;
		}
		if (painUntil != null)
		{
			return painUntil.ContainsKey(part);
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	public State GetState(string part)
	{
		//IL_00b0: Expected I4, but got Obj
		if (part != null)
		{
			if (painUntil != null)
			{
				if (painUntil.ContainsKey(part))
				{
					return State.Pain;
				}
				if (stiffLeft != null)
				{
					if (stiffLeft.ContainsKey(part))
					{
						return State.Stiff;
					}
					goto IL_009c;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (State)ex;
		}
		goto IL_009c;
		IL_009c:
		return State.Normal;
	}

	public float GetPainRemaining(string part)
	{
		//IL_014f: Expected F4, but got I4
		//IL_00d9: Expected Obj, but got I4
		float num4;
		if (part != null)
		{
			bool flag = painUntil == null;
			float num2 = default;
			float num = num2;
			if (!flag)
			{
				if (!painUntil.TryGetValue(part, out var value))
				{
					goto IL_0146;
				}
				MassageStateManager massageStateManager = MassageStateManager.Instance;
				bool flag2 = (object)MassageStateManager.Instance == null;
				num = num2;
				if (!flag2)
				{
					MassageState massageState = massageStateManager.State;
					bool flag3 = massageStateManager.State == null;
					float num3 = default;
					num = num3;
					if (!flag3)
					{
						float[] array = painMinutes;
						bool flag4 = painMinutes == null;
						num = num3;
						if (!flag4)
						{
							object obj = array.Length - 1;
							num4 = massageState.time - value;
							if (0f > num4)
							{
								goto IL_0146;
							}
							if (num4 > array[obj])
							{
								return array[obj];
							}
							goto IL_01ab;
						}
					}
				}
			}
			throw new NullReferenceException();
		}
		goto IL_0146;
		IL_01ab:
		return num4;
		IL_0146:
		num4 = 0f;
		goto IL_01ab;
	}

	public void ModifyEffect(string part, ref float relaxation, ref float arousal)
	{
		//IL_00eb: Expected F4, but got I4
		if (part == null)
		{
			return;
		}
		float num;
		if (!painUntil.ContainsKey(part))
		{
			if (!stiffLeft.ContainsKey(part))
			{
				return;
			}
			if (relaxation.m_value > 0f)
			{
				float value = stiffRelaxationMultiplier * relaxation.m_value;
				relaxation.m_value = value;
			}
			if (!(arousal.m_value > 0f))
			{
				return;
			}
			num = stiffArousalMultiplier;
		}
		else
		{
			float num2 = relaxation.m_value;
			if (relaxation.m_value > 0f)
			{
				num2 = 0f;
			}
			float value2 = num2 + painRelaxationOffset;
			relaxation.m_value = value2;
			if (!(arousal.m_value > 0f))
			{
				return;
			}
			num = painArousalMultiplier;
		}
		float value3 = num * arousal.m_value;
		arousal.m_value = value3;
	}

	public bool WillStartPain(string pose, string actionKey, string part)
	{
		//IL_0140: Expected I4, but got Obj
		//IL_00bb: Expected Obj, but got I4
		//IL_00c5: Unknown result type (might be due to invalid IL or missing references)
		//IL_00ca: Expected Obj, but got Unknown
		//IL_00d4: Unknown result type (might be due to invalid IL or missing references)
		//IL_00d9: Expected I4, but got Unknown
		//IL_00ee: Unknown result type (might be due to invalid IL or missing references)
		//IL_00f3: Expected I4, but got Unknown
		if (string.IsNullOrEmpty(part) || MRouteMassage.IsOn)
		{
			goto IL_0124;
		}
		if (part != null)
		{
			if (painUntil == null)
			{
				goto IL_0132;
			}
			if (painUntil.ContainsKey(part))
			{
				goto IL_0124;
			}
		}
		string key = pose + "|" + actionKey;
		if (actionScores != null)
		{
			bool flag = actionScores.TryGetValue(key, out var value);
			object obj = value + 1;
			object obj2 = obj - painScoreAt;
			int num = obj ^ painScoreAt;
			object obj3 = obj ^ obj2;
			int num2 = num & obj3;
			bool flag2 = num2 < 0;
			bool flag3 = (nint)obj2 < 0;
			return flag3 == flag2;
		}
		goto IL_0132;
		IL_0124:
		return false;
		IL_0132:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	public float PainStartRelaxation(float relaxation)
	{
		float num = default;
		if (num > 0f)
		{
		}
		return 0f + painStartRelaxation;
	}

	public void BeginCombo()
	{
		actionScores.Clear();
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		massageState.hurtInCombo = false;
	}

	public void OnActionStarted(string pose, string actionKey, string part, bool rejected, float timeAtActionEnd)
	{
		PainStartedThisAction = false;
		int value = default;
		if (value != 0 || string.IsNullOrEmpty(part))
		{
			return;
		}
		bool flag = part != null && painUntil.ContainsKey(part);
		PainContinuedThisAction = flag;
		bool flag2 = massagedParts.Add(part);
		if (MRouteMassage.IsOn)
		{
			return;
		}
		string actionId = pose + "|" + actionKey;
		float timeAtActionEnd2 = default;
		UpdatePain(actionId, part, timeAtActionEnd2);
		if (!stiffLeft.TryGetValue(part, out value))
		{
			return;
		}
		int num = value - 1;
		if (num <= 0)
		{
			bool flag3 = stiffLeft.Remove(part);
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			int stiffRelieved = massageState.stiffRelieved + 1;
			massageState.stiffRelieved = stiffRelieved;
			Action<string> onChanged = PartCondition.m_OnChanged;
			if (PartCondition.m_OnChanged != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v86.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
		else
		{
			((Dictionary<object, int>)(object)stiffLeft)[(object)part] = num;
		}
	}

	private unsafe void UpdatePain(string actionId, string part, float timeAtActionEnd)
	{
		//IL_07eb: Expected I, but got Obj
		//IL_081c: Expected Obj, but got I
		//IL_0284: Expected Obj, but got I
		//IL_03e4: Expected F4, but got I4
		//IL_088f: Expected F4, but got I4
		//IL_04cf: Expected Obj, but got I4
		//IL_04ed: Expected Obj, but got I4
		//IL_04fc: Expected Obj, but got I4
		//IL_0491: Expected Obj, but got I4
		//IL_031b: Expected Obj, but got I4
		//IL_0355: Expected Obj, but got F4
		//IL_046f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0474: Expected Obj, but got Unknown
		//IL_0396: Expected Obj, but got F4
		//IL_03bd: Expected Obj, but got F4
		//IL_0694: Expected Obj, but got I
		//IL_06f2: Expected Obj, but got I
		bool flag = actionScores == null;
		List<object> list = (List<object>)(object)actionScores;
		int num3;
		bool flag8;
		float num7;
		if (!flag)
		{
			Dictionary<string, int>.KeyCollection keys = actionScores.Keys;
			List<string> list2 = (List<string>)(object)new List<object>(keys);
			bool flag2 = list2 == null;
			list = (List<object>)(object)list2;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				string text = default;
				while (enumerator.MoveNext())
				{
					if (!(text != actionId))
					{
						continue;
					}
					if (actionScores != null)
					{
						int num = actionScores[text];
						if (num > 1)
						{
							if (actionScores == null)
							{
								throw new NullReferenceException();
							}
							int num2 = actionScores[text];
							int value = num2 - 1;
							((Dictionary<object, int>)(object)actionScores)[(object)text] = value;
						}
						else
						{
							if (actionScores == null)
							{
								throw new NullReferenceException();
							}
							bool flag3 = actionScores.Remove(text);
						}
						continue;
					}
					throw new NullReferenceException();
				}
				((List<string>.Enumerator*)(&enumerator))->Dispose();
				bool flag4 = actionScores == null;
				list = (List<object>)(object)actionScores;
				if (!flag4)
				{
					bool flag5 = actionScores.TryGetValue(actionId, out var value2);
					num3 = value2 + 1;
					bool flag6 = actionScores == null;
					list = (List<object>)(object)actionScores;
					if (!flag6)
					{
						((Dictionary<object, int>)(object)actionScores)[(object)actionId] = num3;
						bool flag7 = painUntil == null;
						list = (List<object>)(object)painUntil;
						if (!flag7)
						{
							flag8 = painUntil.ContainsKey(part);
							if (!flag8 && num3 < painScoreAt)
							{
								return;
							}
							nint num4 = (nint)typeof(MassageStateManager);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v963 @ rax_v32 (Il2CppClass<MassageStateManager>)+B8]");
							nint num5 = 0;
							MassageStateManager massageStateManager = MassageStateManager.Instance;
							bool flag9 = (object)MassageStateManager.Instance == null;
							list = (List<object>)num5;
							if (!flag9)
							{
								MassageState massageState = massageStateManager.State;
								bool flag10 = massageStateManager.State == null;
								list = (List<object>)num5;
								if (!flag10)
								{
									massageState.hurtInCombo = true;
									bool flag11 = part == null;
									string text2 = text;
									nint num6 = 0;
									if (!flag11)
									{
										bool flag12 = painUntil.TryGetValue(part, out var value3);
										bool flag13 = !flag12;
										text2 = text;
										num6 = (nint)(&value3);
										if (!flag13)
										{
											MassageStateManager massageStateManager2 = MassageStateManager.Instance;
											MassageState massageState2 = massageStateManager2.State;
											float[] array = painMinutes;
											object obj = array.Length - 1;
											num7 = massageState2.time - value3;
											bool flag14 = 0f > num7;
											text2 = (string)array[obj];
											num6 = (nint)(&value3);
											if (!flag14)
											{
												bool flag15 = !(num7 > array[obj]);
												text2 = (string)array[obj];
												num6 = (nint)(&value3);
												if (!flag15)
												{
													text2 = (string)array[obj];
													num7 = array[obj];
													num6 = (nint)(&value3);
												}
												goto IL_087b;
											}
										}
									}
									num7 = 0f;
									goto IL_087b;
								}
							}
						}
					}
				}
			}
		}
		goto IL_072c;
		IL_087b:
		bool flag16 = !flag8;
		float num8 = 0f;
		if (!flag16)
		{
			float[] array2 = painMinutes;
			bool flag17 = painMinutes == null;
			list = null;
			if (flag17)
			{
				goto IL_072c;
			}
			nint num6 = array2.Length;
			List<object> list3 = null;
			List<object> list4 = null;
			while (true)
			{
				if ((nint)list4 < num6)
				{
					num8 = array2[(object)list3];
					if (array2[(object)list3] > num7)
					{
						break;
					}
					list3 = (List<object>)(list3 + 1);
					list4 = list3;
					continue;
				}
				object obj2 = array2.Length - 1;
				num8 = array2[obj2];
				break;
			}
		}
		if (num3 >= painScoreAt)
		{
			float[] array3 = painMinutes;
			bool flag18 = painMinutes == null;
			list = (List<object>)num3;
			if (flag18)
			{
				goto IL_072c;
			}
			object obj3 = array3.Length - 1;
			object obj4 = num3 - painScoreAt;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
			{
				obj4 = obj3;
			}
			num7 = array3[obj4];
			if (!(num8 > array3[obj4]))
			{
				num8 = array3[obj4];
			}
		}
		float value4 = timeAtActionEnd - num8;
		((Dictionary<object, float>)(object)painUntil)[(object)part] = value4;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		object arg2 = default;
		string message = $"[PartCondition] {part} pain {arg:0.#} min (action score {arg2})";
		Debug.Log(message);
		if (flag8)
		{
			return;
		}
		PainStartedThisAction = true;
		Action<string> onChanged = PartCondition.m_OnChanged;
		if (PartCondition.m_OnChanged != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v1222.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
		}
		_003CPainLineRoutine_003Ed__52 obj5 = new _003CPainLineRoutine_003Ed__52(0);
		obj5._003C_003E1__state = 0;
		Coroutine coroutine = StartCoroutine(obj5);
		bool flag19 = painedOnce == null;
		list = (List<object>)(object)painedOnce;
		if (!flag19)
		{
			if (!painedOnce.Add(part))
			{
				return;
			}
			list = (List<object>)(object)DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v133 @ rcx_v10 (System.Collections.Generic.List`1<System.Object>)+28]");
				PlayerData playerData = (PlayerData)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v133 @ rcx_v10 (System.Collections.Generic.List`1<System.Object>)+28]");
				if ((nint)0 != 0)
				{
					if (playerData.smChoice != 1)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v133 @ rcx_v10 (System.Collections.Generic.List`1<System.Object>)+28]");
						((PlayerData)0).AddM(mGainOnPain);
						UnityEngine.Object.FindFirstObjectByType<UIManager>()?.UpdateSM();
					}
					return;
				}
			}
		}
		goto IL_072c;
		IL_072c:
		throw new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CPainLineRoutine_003Ed__52))]
	private IEnumerator PainLineRoutine()
	{
		_003CPainLineRoutine_003Ed__52 obj = new _003CPainLineRoutine_003Ed__52(0);
		obj._003C_003E1__state = 0;
		return obj;
	}

	private float NextStep(float remaining)
	{
		//IL_0020: Expected Obj, but got I4
		//IL_0029: Expected Obj, but got I4
		//IL_00b0: Expected Obj, but got I4
		//IL_008e: Unknown result type (might be due to invalid IL or missing references)
		//IL_0093: Expected Obj, but got Unknown
		float[] array = painMinutes;
		float num2 = default;
		float num = num2;
		object obj = 0;
		object obj2 = 0;
		while (true)
		{
			if ((nint)obj < array.Length)
			{
				if ((nint)obj2 < array.Length)
				{
					num = array[obj2];
					if (array[obj2] > remaining)
					{
						break;
					}
					obj2++;
					obj = obj2;
					continue;
				}
			}
			else
			{
				object obj3 = array.Length - 1;
				if ((nint)obj3 < array.Length)
				{
					num = array[obj3];
					break;
				}
			}
			throw new IndexOutOfRangeException();
		}
		return num;
	}

	private void UpdateStiff(string part)
	{
		if (!stiffLeft.TryGetValue(part, out var value))
		{
			return;
		}
		int num = value - 1;
		if (num <= 0)
		{
			bool flag = stiffLeft.Remove(part);
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			int stiffRelieved = massageState.stiffRelieved + 1;
			massageState.stiffRelieved = stiffRelieved;
			Action<string> onChanged = PartCondition.m_OnChanged;
			if (PartCondition.m_OnChanged != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v154.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
		else
		{
			((Dictionary<object, int>)(object)stiffLeft)[(object)part] = num;
		}
	}

	public void SaveNeglect()
	{
		//IL_0044: Expected I, but got Obj
		//IL_00cf: Expected Obj, but got I4
		//IL_007c: Expected Obj, but got I
		//IL_04a4: Expected Obj, but got I4
		//IL_034a: Expected Obj, but got I4
		//IL_0360: Expected Obj, but got I
		//IL_0369: Unknown result type (might be due to invalid IL or missing references)
		//IL_036e: Expected Obj, but got Unknown
		//IL_0376: Unknown result type (might be due to invalid IL or missing references)
		//IL_037b: Expected Obj, but got Unknown
		//IL_0110: Expected I, but got Obj
		//IL_019b: Expected Obj, but got I4
		//IL_0148: Expected Obj, but got I
		//IL_04db: Expected Obj, but got I4
		//IL_01be: Unknown result type (might be due to invalid IL or missing references)
		//IL_01c3: Expected Obj, but got Unknown
		//IL_038d: Expected Obj, but got I4
		//IL_03a3: Expected Obj, but got I
		//IL_03ac: Unknown result type (might be due to invalid IL or missing references)
		//IL_03b1: Expected Obj, but got Unknown
		//IL_03b9: Unknown result type (might be due to invalid IL or missing references)
		//IL_03be: Expected Obj, but got Unknown
		if (SRouteMassage.IsOn)
		{
			return;
		}
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		IEnumerable<string> allParts = MassageActionTable.GetAllParts();
		IEnumerator<string> enumerator = allParts.GetEnumerator();
		IEnumerable<string> enumerable = default;
		object obj7 = default;
		object obj8 = default;
		object obj15 = default;
		string part = default;
		while (true)
		{
			object obj;
			object obj6;
			if (enumerable != null)
			{
				nint num = (nint)enumerable;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ r10_v6 (Il2CppClass<System.Collections.Generic.IEnumerable`1<System.String>>)+12E]");
				if ((nint)0 >= (nint)0)
				{
					goto IL_00bc;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ r10_v6 (Il2CppClass<System.Collections.Generic.IEnumerable`1<System.String>>)+B0]");
				obj = 0;
				int num2 = 0;
				while (true)
				{
					object obj2 = num2 + num2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ r8_v7+v430 @ rax_v66*8]");
					if (0 == (nint)typeof(IEnumerator))
					{
						break;
					}
					num2++;
					int num3 = num2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ r10_v6 (Il2CppClass<System.Collections.Generic.IEnumerable`1<System.String>>)+12E]");
					if ((nint)num3 < (nint)0)
					{
						continue;
					}
					goto IL_00bc;
				}
				object obj3 = num2 + num2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ r8_v7+8+v486 @ rcx_v50*8]");
				object obj4 = (nint)0 << 4;
				object obj5 = obj4 + 312;
				obj6 = obj5 + num;
				goto IL_0522;
			}
			throw new NullReferenceException();
			IL_00bc:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
			obj = 0;
			obj6 = obj7;
			goto IL_0522;
			IL_0522:
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v491 @ rdx_v9] (should have been resolved before IL gen)");
			_003C_003Ec__DisplayClass55_0 CS_0024_003C_003E8__locals6;
			object obj9;
			object obj14;
			if (obj8 != null)
			{
				CS_0024_003C_003E8__locals6 = new _003C_003Ec__DisplayClass55_0();
				if (enumerable != null)
				{
					nint num4 = (nint)enumerable;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v350 @ r10_v8 (Il2CppClass<System.Collections.Generic.IEnumerable`1<System.String>>)+12E]");
					if ((nint)0 >= (nint)0)
					{
						goto IL_0188;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v350 @ r10_v8 (Il2CppClass<System.Collections.Generic.IEnumerable`1<System.String>>)+B0]");
					obj9 = 0;
					int num5 = 0;
					while (true)
					{
						object obj10 = num5 + num5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v621 @ r8_v9+v560 @ rax_v61*8]");
						if (0 == (nint)typeof(IEnumerator<string>))
						{
							break;
						}
						num5++;
						int num6 = num5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v350 @ r10_v8 (Il2CppClass<System.Collections.Generic.IEnumerable`1<System.String>>)+12E]");
						if ((nint)num6 < (nint)0)
						{
							continue;
						}
						goto IL_0188;
					}
					object obj11 = num5 + num5;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v621 @ r8_v9+8+v616 @ rcx_v44*8]");
					object obj12 = (nint)0 << 4;
					object obj13 = obj12 + 312;
					obj14 = obj13 + num4;
					goto IL_0549;
				}
				throw new NullReferenceException();
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180566280");
			return;
			IL_0188:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
			obj9 = 0;
			obj14 = obj15;
			goto IL_0549;
			IL_0549:
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v622 @ rdx_v14] (should have been resolved before IL gen)");
			if (CS_0024_003C_003E8__locals6 != null)
			{
				CS_0024_003C_003E8__locals6.part = part;
				IEnumerable<string> enumerable2 = (IEnumerable<string>)(CS_0024_003C_003E8__locals6 + 16);
				if (instance.nowPlayer != null)
				{
					Predicate<PartNeglect> match = (Predicate<object>)((PartNeglect n) =>
					{
						//IL_0048: Expected I4, but got Obj
						if (n == null)
						{
							NullReferenceException ex = new NullReferenceException();
							return (byte)(int)ex != 0;
						}
						return n.part == CS_0024_003C_003E8__locals6.part;
					});
					if (nowPlayer.partNeglect != null)
					{
						PartNeglect partNeglect = nowPlayer.partNeglect.Find(match);
						bool flag = partNeglect != null;
						PartNeglect partNeglect2 = partNeglect;
						if (!flag)
						{
							PartNeglect partNeglect3 = new PartNeglect();
							if (partNeglect3 == null)
							{
								throw new NullReferenceException();
							}
							partNeglect3.part = CS_0024_003C_003E8__locals6.part;
							if (nowPlayer.partNeglect == null)
							{
								break;
							}
							nowPlayer.partNeglect.Add(partNeglect3);
							partNeglect2 = partNeglect3;
						}
						if (massagedParts != null)
						{
							int sessions;
							if (((HashSet<object>)(object)massagedParts).Contains((object)CS_0024_003C_003E8__locals6.part))
							{
								sessions = 0;
							}
							else
							{
								if (partNeglect2 == null)
								{
									throw new NullReferenceException();
								}
								sessions = partNeglect2.sessions + 1;
							}
							partNeglect2.sessions = sessions;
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
		throw new NullReferenceException();
	}

	private unsafe void PickStiffParts()
	{
		//IL_0499: Expected I, but got Obj
		//IL_04c1: Expected VT, but got Obj
		//IL_0037: Expected Obj, but got I
		//IL_007d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0082: Expected VT, but got Unknown
		//IL_00d4: Expected VT, but got I4
		//IL_0146: Expected VT, but got I4
		//IL_057e: Expected VT, but got Ref
		//IL_05f7: Expected VT, but got Obj
		//IL_03f7: Expected VT, but got I
		_003C_003Ec__DisplayClass56_0 CS_0024_003C_003E8__locals12 = new _003C_003Ec__DisplayClass56_0();
		nint num = (nint)typeof(DataManager);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ rax_v5 (Il2CppClass<DataManager>)+E4]");
		bool flag = (nint)0 != 0;
		List<string>.Enumerator enumerator = (List<string>.Enumerator)DataManager.instance;
		if ((object)DataManager.instance != null && CS_0024_003C_003E8__locals12 != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v311 @ rcx_v8 (System.Collections.Generic.List`1<System.String>+Enumerator<System.String>)+28]");
			CS_0024_003C_003E8__locals12.player = (PlayerData)0;
			IEnumerable<string> allParts = MassageActionTable.GetAllParts();
			List<string> list = (List<string>)(object)new List<object>(allParts);
			Dictionary<string, float> tieBreak = new Dictionary<string, float>();
			CS_0024_003C_003E8__locals12.tieBreak = tieBreak;
			enumerator = (List<string>.Enumerator)(CS_0024_003C_003E8__locals12 + 24);
			if (list != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator2 = default;
				List<string> list2 = default;
				while (enumerator2.MoveNext())
				{
					float value = UnityEngine.Random.value;
					bool flag2 = CS_0024_003C_003E8__locals12.tieBreak == null;
					enumerator = (List<string>.Enumerator)0;
					if (!flag2)
					{
						((Dictionary<object, float>)(object)CS_0024_003C_003E8__locals12.tieBreak)[(object)list2] = value;
						continue;
					}
					throw new NullReferenceException();
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
				Comparison<string> comparison = (Comparison<object>)((string a, string b) =>
				{
					//IL_00b2: Expected I4, but got Obj
					int neglect = GetNeglect(CS_0024_003C_003E8__locals12.player, b);
					int neglect2 = GetNeglect(CS_0024_003C_003E8__locals12.player, a);
					int num5 = default;
					int num4 = num5.CompareTo(neglect2);
					if (num4 == 0)
					{
						if (CS_0024_003C_003E8__locals12.tieBreak != null)
						{
							float num6 = ((Dictionary<object, float>)(object)CS_0024_003C_003E8__locals12.tieBreak)[(object)a];
							if (CS_0024_003C_003E8__locals12.tieBreak != null)
							{
								float value2 = ((Dictionary<object, float>)(object)CS_0024_003C_003E8__locals12.tieBreak)[(object)b];
								float num7 = default;
								num4 = num7.CompareTo(value2);
								goto IL_009f;
							}
						}
						NullReferenceException ex = new NullReferenceException();
						return (int)ex;
					}
					goto IL_009f;
					IL_009f:
					return num4;
				});
				((List<object>)(object)list).Sort((Comparison<object>)comparison);
				Dictionary<string, List<string>> dictionary = new Dictionary<string, List<string>>();
				List<string> poses = MassageActionTable.GetPoses();
				bool flag3 = poses == null;
				enumerator = (List<string>.Enumerator)0;
				if (!flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					while (enumerator2.MoveNext())
					{
						List<string> parts = MassageActionTable.GetParts((string)(object)list2);
						if (dictionary != null)
						{
							((Dictionary<object, object>)(object)dictionary)[(object)list2] = parts;
							continue;
						}
						throw new NullReferenceException();
					}
					((List<string>.Enumerator*)(&enumerator2))->Dispose();
					bool flag4 = dictionary == null;
					enumerator = (List<string>.Enumerator)(&enumerator2);
					if (!flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
						Dictionary<object, object>.Enumerator enumerator3 = default;
						List<string> list3 = default;
						List<string> list4 = default;
						while (enumerator3.MoveNext())
						{
							int maxExclusive = stiffPerPoseMax + 1;
							int num2 = UnityEngine.Random.Range(stiffPerPoseMin, maxExclusive);
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
							while (true)
							{
								if (enumerator2.MoveNext())
								{
									int num3 = CountStiff(list3);
									if (num3 < num2)
									{
										bool flag5 = list3 == null;
										Dictionary<string, int> dictionary2 = (Dictionary<string, int>)(object)this;
										if (!flag5)
										{
											if (!((List<object>)(object)list3).Contains((object)list4))
											{
												continue;
											}
											bool flag6 = stiffLeft == null;
											dictionary2 = stiffLeft;
											if (!flag6)
											{
												bool flag7 = stiffLeft.ContainsKey((string)(object)list4);
												flag = flag7;
												if (flag7)
												{
													continue;
												}
												bool flag8 = WouldOverfill((string)(object)list4, dictionary);
												flag = flag8;
												if (!flag8)
												{
													bool flag9 = stiffLeft == null;
													dictionary2 = stiffLeft;
													if (flag9)
													{
														throw new NullReferenceException();
													}
													((Dictionary<object, int>)(object)stiffLeft)[(object)list4] = relieveCount;
													dictionary2 = (Dictionary<string, int>)(object)stiffOrder;
													if (stiffOrder == null)
													{
														throw new NullReferenceException();
													}
													((Dictionary<string, int>)(object)stiffOrder)[(string)(object)list4] = 0;
													Action<string> onChanged = PartCondition.m_OnChanged;
													bool flag10 = PartCondition.m_OnChanged == null;
													flag = flag8;
													if (!flag10)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v895.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
														flag = flag8;
													}
												}
												continue;
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									((List<string>.Enumerator*)(&enumerator2))->Dispose();
									break;
								}
								((List<string>.Enumerator*)(&enumerator2))->Dispose();
								break;
							}
						}
						((Dictionary<string, List<string>>.Enumerator*)(&enumerator3))->Dispose();
						enumerator = (List<string>.Enumerator)MassageStateManager.Instance;
						if ((object)MassageStateManager.Instance != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v311 @ rcx_v8 (System.Collections.Generic.List`1<System.String>+Enumerator<System.String>)+20]");
							enumerator = (List<string>.Enumerator)0;
							List<string> list5 = stiffOrder;
							if (stiffOrder != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v311 @ rcx_v8 (System.Collections.Generic.List`1<System.String>+Enumerator<System.String>)+20]");
								if ((nint)0 != 0)
								{
									_ = list5._size;
									return;
								}
							}
						}
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private unsafe int CountStiff(List<string> parts)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		int num = 0;
		List<object>.Enumerator enumerator = default;
		string key = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				if (stiffLeft == null)
				{
					break;
				}
				if (stiffLeft.ContainsKey(key))
				{
					num++;
				}
				continue;
			}
			((List<string>.Enumerator*)(&enumerator))->Dispose();
			return num;
		}
		throw new NullReferenceException();
	}

	private bool WouldOverfill(string part, Dictionary<string, List<string>> partsByPose)
	{
		//IL_009e: Expected I, but got Obj
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
		nint num = 0;
		Dictionary<object, object>.Enumerator enumerator = default;
		List<object> list = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
				if (list == null)
				{
					break;
				}
				bool flag = list.Contains(part);
				bool flag2 = !flag;
				num = 0;
				if (!flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
					int num2 = CountStiff((List<string>)(object)list);
					bool flag3 = num2 < stiffPerPoseMax;
					num = unchecked((nint)null);
					if (!flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
						return true;
					}
				}
				continue;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			return false;
		}
		throw new NullReferenceException();
	}

	private static int GetNeglect(PlayerData player, string part)
	{
		//IL_00bd: Expected I4, but got Obj
		//IL_0080: Expected I4, but got Obj
		_003C_003Ec__DisplayClass59_0 CS_0024_003C_003E8__locals3 = new _003C_003Ec__DisplayClass59_0();
		if (CS_0024_003C_003E8__locals3 != null)
		{
			CS_0024_003C_003E8__locals3.part = part;
			if (player != null)
			{
				Predicate<PartNeglect> match = (Predicate<object>)((PartNeglect n) =>
				{
					//IL_0048: Expected I4, but got Obj
					if (n == null)
					{
						NullReferenceException ex2 = new NullReferenceException();
						return (byte)(int)ex2 != 0;
					}
					return n.part == CS_0024_003C_003E8__locals3.part;
				});
				if (player.partNeglect != null)
				{
					int num = (int)player.partNeglect.Find(match);
					if (num != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal3 @ rax_v9 (System.Int32)+18]");
						return 0;
					}
					return num;
				}
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
	}
}
