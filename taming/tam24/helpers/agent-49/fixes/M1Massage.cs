using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using Spine;
using Spine.Unity;
using UnityEngine;
using WRMY.Lobby;

// Reconstructed from the recovered Assembly-CSharp.dll
// (sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9,
// Cpp2IL-lifted IL plus ILSpy 11.3.0.10298 decompilation):
//   get_Instance 0x64c7c, set_Instance 0x64c94, get_CanUndress 0x64cb0,
//   get_IsActive 0x64d9c, get_Playable 0x64e20, get_State 0x64e78,
//   get_Runner 0x64ec8, Awake 0x64f18, OnDestroy 0x64f70,
//   OnLanguageChanged 0x64fe4, Begin 0x65018, Stop 0x65218, Refresh 0x652dc,
//   Play 0x65698, PlayRoutine 0x6576c, PlayCutAnimation 0x657cc,
//   LimitRoutine 0x65980, ClimaxRoutine 0x659c4, End 0x65a08,
//   Undress 0x65a4c, MinOrgasm 0x65ab8, MaxToleranceLevel 0x65b80,
//   GetToleranceLevel 0x65ca8, ExpToNext 0x65cf0, AddToleranceExp 0x65d10,
//   RefreshTolerance 0x66104, FindTolerance 0x6622c, LoadTable 0x66330,
//   .ctor 0x66758; compiler-generated iterator MoveNext bodies (not written
//   out here, replaced by the C# yield methods below):
//   <PlayRoutine>d__40.MoveNext 0x1c5094,
//   <LimitRoutine>d__42.MoveNext 0x1c4e40,
//   <ClimaxRoutine>d__43.MoveNext 0x1c4980,
//   <End>d__44.MoveNext 0x1c4c70,
//   <Undress>d__45.MoveNext 0x1c645c.
//
// The nested M1Action struct (key, limit, orgasm, minOrgasm, maxOrgasm, exp),
// the serialized fields/attributes/defaults, the properties and the surviving
// IL of every method body below are taken from the lifted IL. The following
// expressions are HYPOTHESIS: Cpp2IL dropped the loads (uninitialized locals /
// "Unmanaged memory load" notes) or boxed arguments (il2cpp_value_box) and
// only the surrounding control flow survives:
//   - Begin: the three boxed arguments of the interpolated Debug.Log start
//     line are dropped (notes at IL_00cd, IL_01d1, IL_01e4; MaxToleranceLevel
//     is only called on the null-tolerance path) and restored as pose,
//     t?.level ?? 1 and MaxToleranceLevel().
//   - Refresh: the field stores of the two ActionListPanel.CustomEntry values
//     are missing (opaque locals 39/41 and 42/43/45). Restored as
//     { key = action.key, interactable = true, onClick, suffix, spaceBefore =
//     false } for each action row and { key = exitKey, interactable = true,
//     onClick = exit, spaceBefore = true } for the exit row; the title Color
//     and the null onReset match ShowCustomEntries' signature.
//   - PlayRoutine: the first string.Format call has dropped the turn counter
//     (unset local 126), the action label (whole M1Action boxed at IL_07df,
//     i.e. action.key) and three unset boxed locals (144/147/150) restored as
//     minOrgasm, action.maxOrgasm and notReady in placeholder order. The
//     ActionListPanel/MassageGauge call arguments that do survive are verbatim.
//   - PlayRoutine: the 100f guard on State.orgasm (placeholder 0f < 100f) is
//     restored as State.orgasm >= 100f, mirroring the explicit limit guard.
//   - PlayCutAnimation: the AddAnimation delay argument is an uninitialized
//     local in IL; restored as 0f.
//   - Undress: the dropped indirect call [v280 @ rcx_v4 (Action<bool>)+18] is
//     restored as done(success); the if (done != null) guard survives at
//     IL_02f6-0315.
//   - AddToleranceExp: the two boxed arguments of the tolerance-up Debug.Log
//     and the boxed {"tolerance_up"} format argument are dropped; restored as
//     pose, tolerance.level and tolerance.level (the only values in scope that
//     match the surrounding stores at IL_01e1).
//   - LoadTable: the M1Action struct stores are dropped; the CSV columns 0..5
//     are mapped to key/limit/orgasm/minOrgasm/maxOrgasm/exp in declaration
//     order, and the surviving `!(limit > 0f)` guard clamps limit to 100f.
//   - MaxToleranceLevel: the conv.i4 between the double bound check and the
//     return is dropped; restored as (int)level after the 1..7 bounds.
//   - PlayCutAnimation: the lifted IL shows `ldfld Skeleton::data` (Cpp2IL
//     inlines the Spine property getter); written as `Skeleton.Data`, the
//     public accessor in the referenced spine-csharp.dll.
//
// The file uses natural C# for the lifted compiler-generated noise
// (_003C classes, [IteratorStateMachine], Cpp2ILHelpers notes and inserted
// NullReferenceException/ceq artifacts are omitted).

public class M1Massage : MonoBehaviour
{
	private struct M1Action
	{
		public string key;

		public float limit;

		public float orgasm;

		public float minOrgasm;

		public float maxOrgasm;

		public int exp;
	}

	[Header("Demo")]
	[Tooltip("Play M1 in the demo build too. Off = the SM list stays locked in the demo")]
	[SerializeField]
	private bool playableInDemo;

	[Header("Limit")]
	[Tooltip("Limit gain is divided by (1 + M / this). M 50 -> half")]
	[SerializeField]
	private float mHalfLimit = 50f;

	[Header("Not Ready (orgasm below the action's minimum)")]
	[Tooltip("Limit gain multiplier when orgasm is 0 (fully not ready). Scales down to x1 at the minimum")]
	[SerializeField]
	private float notReadyLimitMultiplier = 2f;

	[Tooltip("Orgasm gain multiplier when orgasm is 0 (fully not ready). Scales up to x1 at the minimum")]
	[Range(0f, 1f)]
	[SerializeField]
	private float notReadyOrgasmMultiplier = 0.2f;

	[Header("Tolerance")]
	[Tooltip("Exp needed from level 1 to 2. Each next level needs this much more")]
	[SerializeField]
	private int toleranceExpStep = 20;

	[Tooltip("Action minimum orgasm lowered per tolerance level above 1")]
	[SerializeField]
	private float minOrgasmCutPerTolerance = 5f;

	[Header("Playback")]
	[SerializeField]
	private float actionSeconds = 1.6f;

	private readonly List<M1Action> actions = new List<M1Action>(); // tam24 a49: restore .ctor 0x66758 field init (raw388 lines 1949-1951)

	private bool active;

	private bool playing;

	private int turn;

	private int pose;

	private float savedLimit;

	private readonly bool[] undressPushed = new bool[2]; // tam24 a49: restore .ctor 0x66758 field init

	private string exitKey;

	private Color titleColor;

	private Action exit;

	private Coroutine routine;

	public static M1Massage Instance { get; private set; }

	public static bool CanUndress
	{
		get
		{
			return Instance != null && Instance.active && !Instance.playing;
		}
	}

	public static bool IsActive
	{
		get
		{
			return Instance != null && Instance.active;
		}
	}

	public bool Playable
	{
		get
		{
			return !DataManager.IsDemo || playableInDemo;
		}
	}

	private MassageState State
	{
		get
		{
			return MassageStateManager.Instance.State;
		}
	}

	private MonoBehaviour Runner
	{
		get
		{
			if (SMMassage.Instance != null)
			{
				return SMMassage.Instance;
			}
			return this;
		}
	}

	private void Awake()
	{
		Instance = this;
		LoadTable();
		LanguageManager.OnLanguageChanged += OnLanguageChanged;
	}

	private void OnDestroy()
	{
		LanguageManager.OnLanguageChanged -= OnLanguageChanged;
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void OnLanguageChanged()
	{
		if (active)
		{
			Refresh();
		}
	}

	public void Begin(int poseNumber, string exitEntryKey, Color listTitleColor, Action onExit)
	{
		pose = poseNumber;
		exitKey = exitEntryKey;
		exit = onExit;
		titleColor = listTitleColor;
		active = true;
		turn = 1;
		undressPushed[1] = false;
		undressPushed[0] = false;
		savedLimit = State.limit;
		State.limit = 0f;
		State.orgasm = 0f;
		if (MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(true, -1f);
		}
		RefreshTolerance();
		ArinTolerance tolerance = FindTolerance(pose);
		// HYPOTHESIS: boxed log arguments dropped (see header).
		Debug.Log(string.Format("[M1] Start: pose {0}, tolerance Lv{1} (max Lv{2})", pose, tolerance != null ? tolerance.level : 1, MaxToleranceLevel()));
		Refresh();
	}

	public void Stop()
	{
		if (!active)
		{
			return;
		}
		if (routine != null)
		{
			Runner.StopCoroutine(routine);
		}
		routine = null;
		active = false;
		State.limit = savedLimit;
	}

	private void Refresh()
	{
		if (ActionListPanel.Instance == null)
		{
			return;
		}
		List<ActionListPanel.CustomEntry> list = new List<ActionListPanel.CustomEntry>();
		foreach (M1Action action in actions)
		{
			float orgasm = State.orgasm;
			string suffix = null;
			if (orgasm >= action.maxOrgasm)
			{
				suffix = " <color=#9A9A9A><size=18>" + LanguageManager.GetText("m1_tag_maxed") + "</size></color>";
			}
			else
			{
				MassageState state = State;
				int level = FindTolerance(pose)?.level ?? 1;
				float cut = (float)(level - 1) * minOrgasmCutPerTolerance;
				float min = action.minOrgasm - cut;
				if (min < 0f)
				{
					min = 0f;
				}
				if (min > state.orgasm)
				{
					suffix = " <color=#E06A6A><size=18>" + LanguageManager.GetText("m1_tag_early") + "</size></color>";
				}
			}
			Action onClick = () =>
			{
				if (active && !playing)
				{
					routine = Runner.StartCoroutine(PlayRoutine(action));
				}
			};
			// HYPOTHESIS: CustomEntry field stores dropped (see header).
			list.Add(new ActionListPanel.CustomEntry
			{
				key = action.key,
				interactable = true,
				onClick = onClick,
				suffix = suffix,
				spaceBefore = false
			});
		}
		// HYPOTHESIS: exit CustomEntry field stores dropped (see header).
		list.Add(new ActionListPanel.CustomEntry
		{
			key = exitKey,
			interactable = true,
			onClick = exit,
			spaceBefore = true
		});
		ActionListPanel.Instance.ShowCustomEntries("sm_m_list_title", list, titleColor, null);
	}

	private void Play(M1Action action)
	{
		if (active && !playing)
		{
			routine = Runner.StartCoroutine(PlayRoutine(action));
		}
	}

	private IEnumerator PlayRoutine(M1Action action)
	{
		playing = true;
		Refresh();
		PlayCutAnimation(action.key);
		HStatus.OnActionContact(action.key, null);
		int level = FindTolerance(pose)?.level ?? 1;
		float minOrgasm = action.minOrgasm - (float)(level - 1) * minOrgasmCutPerTolerance;
		float notReady = 0f;
		if (minOrgasm > 0f)
		{
			notReady = (minOrgasm - State.orgasm) / minOrgasm;
			if (notReady < 0f)
			{
				notReady = 0f;
			}
			else if (notReady > 1f)
			{
				notReady = 1f;
			}
		}
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		float half = (mHalfLimit > 1f) ? mHalfLimit : 1f;
		// HYPOTHESIS: the mHalfLimit < 1f guard is the surviving IL test
		// (1f > mHalfLimit -> 0f), labelled from the Limit tooltip.
		float notReadyLimit = (mHalfLimit < 1f) ? 0f : Mathf.Clamp01(notReady);
		float ratio = nowPlayer.m / half;
		float limitGain = action.limit / (1f + ratio) * (1f + (notReadyLimitMultiplier - 1f) * notReadyLimit);
		float notReadyOrg = Mathf.Clamp01(notReady);
		float orgasmGain = action.orgasm * (1f + (notReadyOrgasmMultiplier - 1f) * notReadyOrg);
		State.limit = Mathf.Min(100f, State.limit + limitGain);
		if (action.maxOrgasm > State.orgasm)
		{
			State.orgasm = Mathf.Min(action.maxOrgasm, State.orgasm + orgasmGain);
		}
		if (MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(false, actionSeconds * 0.8f);
		}
		// HYPOTHESIS: turn, action.key, minOrgasm, maxOrgasm and notReady were
		// dropped boxed arguments (see header).
		Debug.Log(string.Format("[M1] Turn {0}: {1} (min {2:0.#} / max {3:0.#}, not ready {4:0.##}) ", turn, action.key, minOrgasm, action.maxOrgasm, notReady) + string.Format("limit +{0:0.#} -> {1:0.#}, orgasm {2:0.#} -> {3:0.#}", limitGain, State.limit, orgasmGain, State.orgasm));
		yield return new WaitForSeconds(actionSeconds);
		AddToleranceExp(action.exp);
		if (State.limit >= 100f)
		{
			yield return LimitRoutine();
		}
		else if (State.orgasm >= 100f)
		{
			yield return ClimaxRoutine();
		}
		else
		{
			turn++;
			playing = false;
			routine = null;
			Refresh();
		}
	}

	private static void PlayCutAnimation(string key)
	{
		UnityEngine.Object obj;
		if (SMMassage.Instance != null)
		{
			obj = SMMassage.Instance.CutSkeleton;
		}
		else
		{
			obj = null;
		}
		if (obj == null)
		{
			return;
		}
		SkeletonGraphic skeletonGraphic = (SkeletonGraphic)obj;
		if (skeletonGraphic.Skeleton == null)
		{
			return;
		}
		if (skeletonGraphic.Skeleton.Data.FindAnimation(key) != null)
		{
			skeletonGraphic.AnimationState.SetAnimation(0, key, false);
			if (skeletonGraphic.Skeleton.Data.FindAnimation("idle") != null)
			{
				// HYPOTHESIS: delay argument was an uninitialized local (0f).
				skeletonGraphic.AnimationState.AddAnimation(0, "idle", true, 0f);
			}
		}
	}

	private IEnumerator LimitRoutine()
	{
		Debug.Log("[M1] End: limit reached");
		if (SMMassage.Instance != null)
		{
			yield return SMMassage.Instance.SayOnCut($"m1_limit_{UnityEngine.Random.Range(1, 3)}");
		}
		else
		{
			yield return End();
		}
	}

	private IEnumerator ClimaxRoutine()
	{
		Debug.Log("[M1] End: Arin climaxed (M2 not made yet)");
		if (TipToast.Instance != null)
		{
			TipToast.Instance.ShowTextWhen(LanguageManager.GetText("m1_climax_wip"), () => true);
		}
		if (SMMassage.Instance != null)
		{
			yield return SMMassage.Instance.SayOnCut("m1_climax_arin_1");
		}
		else
		{
			yield return End();
		}
	}

	private IEnumerator End()
	{
		yield return new WaitForSeconds(0.4f);
		routine = null;
		Action exitAction = exit;
		playing = false;
		if (exitAction != null)
		{
			exitAction();
		}
	}

	public IEnumerator Undress(bool top, float neededM, Action<bool> done)
	{
		playing = true;
		Refresh();
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		bool success = false;
		string key;
		if (neededM > nowPlayer.m)
		{
			key = "m1_undress_never_1";
		}
		else if (50f < nowPlayer.m || 50f < State.orgasm || undressPushed[top ? 0 : 1])
		{
			key = top ? "m1_undress_bra_1" : "m1_undress_panty_1";
			success = true;
		}
		else
		{
			key = "m1_undress_refuse_1";
		}
		if (SMMassage.Instance != null)
		{
			yield return SMMassage.Instance.SayOnCut(key);
		}
		// HYPOTHESIS: dropped indirect call restored as done(success).
		if (done != null)
		{
			done(success);
		}
		playing = false;
		Refresh();
	}

	private float MinOrgasm(M1Action action)
	{
		int level = FindTolerance(pose)?.level ?? 1;
		float cut = (float)(level - 1) * minOrgasmCutPerTolerance;
		float min = action.minOrgasm - cut;
		if (0f < min)
		{
			return min;
		}
		return 0f;
	}

	private static int MaxToleranceLevel()
	{
		float n = DataManager.instance.nowPlayer.m - 20f;
		float n2 = n / 10f;
		double level = Math.Floor(n2) + 1.0;
		if (level < 1.0)
		{
			return 1;
		}
		return (level > 7.0) ? 7 : (int)level;
	}

	public static int GetToleranceLevel(int pose)
	{
		return FindTolerance(pose)?.level ?? 1;
	}

	private int ExpToNext(int level)
	{
		return level * toleranceExpStep;
	}

	private void AddToleranceExp(int amount)
	{
		if (amount <= 0)
		{
			return;
		}
		ArinTolerance tolerance = FindTolerance(pose);
		if (tolerance == null)
		{
			tolerance = new ArinTolerance
			{
				pose = pose
			};
			DataManager.instance.nowPlayer.arinTolerance.Add(tolerance);
		}
		int maxLevel = MaxToleranceLevel();
		tolerance.exp += amount;
		while (tolerance.level < maxLevel)
		{
			int need = toleranceExpStep * tolerance.level;
			if (tolerance.exp < need)
			{
				break;
			}
			tolerance.level++;
			tolerance.exp -= need;
			// HYPOTHESIS: boxed log/format arguments dropped (see header).
			Debug.Log(string.Format("[M1] Tolerance up: pose {0} -> Lv{1}", pose, tolerance.level));
			LobbyToast.Show(string.Format(LanguageManager.GetText("tolerance_up"), tolerance.level), LanguageManager.GetFont(PlayerPrefs.GetInt("Language", 0)), default(Vector2));
		}
		if (tolerance.level >= maxLevel)
		{
			int cap = toleranceExpStep * tolerance.level;
			if (tolerance.exp >= cap)
			{
				tolerance.exp = cap;
			}
		}
		RefreshTolerance();
	}

	private void RefreshTolerance()
	{
		ArinTolerance tolerance = FindTolerance(pose);
		int level;
		int exp;
		if (tolerance != null)
		{
			level = tolerance.level;
			exp = tolerance.exp;
		}
		else
		{
			level = 1;
			exp = 0;
		}
		if (MassageGaugeUI.Instance == null)
		{
			return;
		}
		int need = level * toleranceExpStep;
		int quotient = exp / need;
		float ratio = Mathf.Clamp01((float)quotient);
		MassageGaugeUI.Instance.SetTolerance(level, ratio);
	}

	private static ArinTolerance FindTolerance(int pose)
	{
		return DataManager.instance.nowPlayer.arinTolerance.Find((ArinTolerance t) => t.pose == pose);
	}

	private void LoadTable()
	{
		TextAsset table = Resources.Load<TextAsset>("M1Table");
		if (table != null)
		{
			CultureInfo invariant = CultureInfo.InvariantCulture;
			List<List<string>> rows = LanguageManager.ParseCsv(table.text);
			for (int i = 1; i < rows.Count; i++)
			{
				List<string> row = rows[i];
				if (row.Count < 6)
				{
					continue;
				}
				if (row[0].Trim().Length == 0)
				{
					continue;
				}
				string key = row[0].Trim();
				float limit;
				float orgasm;
				float minOrgasm;
				float maxOrgasm;
				int exp;
				float.TryParse(row[1].Trim(), NumberStyles.Float, invariant, out limit);
				float.TryParse(row[2].Trim(), NumberStyles.Float, invariant, out orgasm);
				float.TryParse(row[3].Trim(), NumberStyles.Float, invariant, out minOrgasm);
				float.TryParse(row[4].Trim(), NumberStyles.Float, invariant, out maxOrgasm);
				int.TryParse(row[5].Trim(), out exp);
				if (!(limit > 0f))
				{
					limit = 100f;
				}
				actions.Add(new M1Action
				{
					key = key,
					limit = limit,
					orgasm = orgasm,
					minOrgasm = minOrgasm,
					maxOrgasm = maxOrgasm,
					exp = exp
				});
			}
		}
		else
		{
			Debug.LogError("[M1] Resources/M1Table.csv not found");
		}
	}
}
