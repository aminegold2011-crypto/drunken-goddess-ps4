using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;

// Reconstructed from the recovered Assembly-CSharp.dll (Cpp2IL-lifted IL and
// ILSpy 11.3.0.10298 IL dump) plus the raw stripped source for signatures,
// attributes and serialized field defaults.
//
// The original compiler-generated iterator and display classes are replaced
// with ordinary iterator methods and lambdas. Public recovered APIs are used in
// place of private cross-file members:
//   ClearLine(playerText, false) + ClearLine(arinText, false) -> ClearLines()
//   ShowLineText(arinText/playerText, line) -> ShowArinText/ShowPlayerText(line)
//   Finish(true) -> EndTalk(); IsPlaying = true + SetUILocked(true) -> BeginTalk()
//   uiManager.faceTransform -> uiManager.FaceTransform
//   button.m_OnClick -> button.onClick
//
// HYPOTHESIS ledger (the lift lost the jump-table targets or arithmetic
// operands at these sites; all other control flow, calls, keys and defaults
// below are recovered from the lifted method bodies):
//   - UndressRoutine: body is absent from the lift (indirect jump). Flow is
//     inferred from the four stage routines, the shared lastSuccess field and
//     field metadata (rage, sRoute, captured top): stage dispatch is Early ->
//     EarlyRoutine, Mid + "s" -> SRouteRoutine, Mid -> MidRoutine, Late ->
//     LateRoutine; success runs the SlideSwap with SetClothes(false) and then
//     ApplyUndressStats. BeginTalk/EndTalk placement is inferred.
//   - EarlyRoutine: body is absent from the lift. Uses the recovered fields
//     (state, stopKey, chance), earlyMaxChance tooltip, GambleRoulette.Roll and
//     the early/stop/hello voice keys found in the recovered DLL metadata.
//     Branch selection and line order are inferred: first ask shows the tip
//     and intro line, bra stop key selects new/new_2/seen from
//     askedThisSession/braShownBefore, chance is rounded earlyMaxChance scaled
//     by arousal, the request consumes requestCostSeconds, success sets
//     lastSuccess, and refusal counts a refusal, costs refusalRelaxationLoss
//     and refreshes the gauge.
//   - MidRoutine: body is absent from the lift. Uses the recovered midRageBelow,
//     midAcceptFrom and refusalRelaxationLoss tooltips plus state/route fields.
//     Success/refusal wording and face poses are inferred.
//   - WakeRoutine: body is absent from the lift. Uses the recovered fields
//     (rage, choice, zoom, n, arinKey, hasArin), StartleOnCue, WakeUp and the
//     wake_1/wake_2/wake_3 arin keys. Choice selection and line ordering are
//     inferred: choice is 1..3, the first existing wake_{choice}_arin_{n} line
//     starts the startle and WakeUp, later parts are shown with Say.
//   - SayParts: the boxed argument of the key suffix was dropped by the lift;
//     n is used as the suffix for n > 1.
//   - CreateWakeButton: the centered anchoredPosition operand was dropped;
//     the top/bottom midpoint is used per the wakeButton tooltip.
//   - SlideSwap: missing-transform home positions default to Vector2.zero.
//   - Place: the lifted body loads an unwritten vector; the offset interpolation
//     home + offset * amount is inferred.
//   - FadeButton: the comparison mask for the fade step was dropped; the
//     absolute delta is used.
//   - Constructor: bodyOutOffset's initializer was popped by the lift; the
//     paired faceOutOffset constant decodes to (-700, 0) and bodyOutOffset is
//     inferred as (-1300, 0).
//   - Null fallbacks: the lifted NullReferenceException/IndexOutOfRangeException
//     "returns" at the TopOn/BottomOn/RouteKey/GetStage null-manager paths are
//     Cpp2IL artifacts; the properties return safe defaults (false, false, "m",
//     Stage.Early) instead of throwing. The same synthetic loop-end/NRE returns
//     in GetVisibleButtonRects are removed; the recovered loop skips null,
//     inactive, and non-RectTransform buttons and returns the list.

public class OptionButtons : MonoBehaviour
{
	private enum Stage
	{
		Early = 0,
		Mid = 1,
		Late = 2
	}

	[Header("Buttons")]
	[SerializeField]
	private Button topButton;

	[SerializeField]
	private Button bottomButton;

	[Tooltip("Shown instead of the two buttons while Arin is asleep. Copied from the top button (centered between the two) if empty")]
	[SerializeField]
	private Button wakeButton;

	[Header("Wake Up")]
	[Tooltip("Relaxation after the player wakes Arin up with the wake button. 90-99 = dozing, so she is still groggy (dozing choice comes next)")]
	[SerializeField]
	private float wakeDozeRelaxation = 95f;

	[Tooltip("Seconds the relaxation gauge takes to drop when she wakes up")]
	[SerializeField]
	private float wakeGaugeDuration;

	[Tooltip("Seconds for the clothes buttons and the wake button to fade out / in when they swap")]
	[SerializeField]
	private float buttonFadeDuration;

	[Header("References")]
	[SerializeField]
	private FaceController faceController;

	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private UIManager uiManager;

	[SerializeField]
	private TimeGaugeUI timeGaugeUI;

	[SerializeField]
	private GambleRoulette gamble;

	[SerializeField]
	private TipToast tipToast;

	[Header("Request")]
	[Tooltip("Seconds of session time used by each undress request")]
	[SerializeField]
	private float requestCostSeconds;

	[Header("Early (before S/M route)")]
	[Tooltip("Beg success chance (%) at arousal 100. Scales linearly with arousal")]
	[SerializeField]
	private float earlyMaxChance;

	[Header("Mid")]
	[Tooltip("Below this arousal she gets angry (rage +1)")]
	[SerializeField]
	private float midRageBelow;

	[Tooltip("From this arousal she agrees. In between she refuses without rage")]
	[SerializeField]
	private float midAcceptFrom;

	[Header("Late")]
	[Tooltip("Chosen route value (S or M) from which the late stage starts")]
	[SerializeField]
	private float lateRouteValue;

	[Tooltip("From this arousal the late-stage lines change to the eager version")]
	[SerializeField]
	private float lateHighArousal;

	[Header("S Route (normal massage)")]
	[Tooltip("S value (%) needed for Arin to take off the bra in the S route")]
	[SerializeField]
	private float sRouteBraS;

	[Tooltip("S value (%) needed for Arin to take off the panties in the S route")]
	[SerializeField]
	private float sRoutePantyS;

	[Header("On Undress")]
	[SerializeField]
	private float relaxationLoss;

	[Tooltip("Relaxation lost when she refuses without getting angry (getting angry costs more, see MassageGaugeUI)")]
	[SerializeField]
	private float refusalRelaxationLoss;

	[SerializeField]
	private float arousalGain;

	[Header("Cut Slide")]
	[Tooltip("Body cut root that slides out (Canvas > Body). Face uses the UIManager face")]
	[SerializeField]
	private RectTransform bodyCut;

	[SerializeField]
	private Vector2 faceOutOffset;

	[SerializeField]
	private Vector2 bodyOutOffset;

	[SerializeField]
	private float slideOutDuration;

	[SerializeField]
	private float slideInDuration;

	[Tooltip("Delay between the face and body cut (they move slightly off-beat)")]
	[SerializeField]
	private float slideStagger;

	[SerializeField]
	private float slideHoldDuration;

	private bool isTalking;

	private bool lastSuccess;

	private bool askedThisSession;

	private Text topLabel;

	private Text bottomLabel;

	private Text wakeLabel;

	public bool TopOn
	{
		get
		{
			MassageStateManager manager = MassageStateManager.Instance;
			if (manager != null && manager.State != null)
			{
				return manager.State.arinBraOn;
			}
			return false;
		}
	}

	public bool BottomOn
	{
		get
		{
			MassageStateManager manager = MassageStateManager.Instance;
			if (manager != null && manager.State != null)
			{
				return manager.State.arinPantyOn;
			}
			return false;
		}
	}

	private static string RouteKey
	{
		get
		{
			DataManager dataManager = DataManager.instance;
			if (dataManager != null && dataManager.nowPlayer != null && dataManager.nowPlayer.smChoice == 1)
			{
				return "s";
			}
			return "m";
		}
	}

	public List<RectTransform> GetVisibleButtonRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		Button[] buttons = new Button[3] { topButton, bottomButton, wakeButton };
		for (int i = 0; i < buttons.Length; i++)
		{
			Button button = buttons[i];
			if (button == null)
			{
				continue;
			}
			GameObject gameObject = button.gameObject;
			if (gameObject == null || !gameObject.activeInHierarchy)
			{
				continue;
			}
			Transform transform = button.transform;
			if (transform != null && transform.GetType() == typeof(RectTransform))
			{
				list.Add((RectTransform)transform);
			}
		}
		return list;
	}

	private void Awake()
	{
		if (topButton != null)
		{
			topButton.onClick.AddListener(() => OnClothesButton(top: true));
		}
		if (bottomButton != null)
		{
			bottomButton.onClick.AddListener(() => OnClothesButton(top: false));
		}
		if (wakeButton == null && topButton != null)
		{
			wakeButton = CreateWakeButton();
		}
		if (wakeButton != null)
		{
			wakeButton.onClick.AddListener(OnWakeButton);
		}
		topLabel = topButton != null ? topButton.GetComponentInChildren<Text>(includeInactive: true) : null;
		bottomLabel = bottomButton != null ? bottomButton.GetComponentInChildren<Text>(includeInactive: true) : null;
		wakeLabel = wakeButton != null ? wakeButton.GetComponentInChildren<Text>(includeInactive: true) : null;
	}

	private Button CreateWakeButton()
	{
		if (topButton == null)
		{
			return null;
		}
		Transform topTransform = topButton.transform;
		if (topTransform == null)
		{
			return null;
		}
		Button button = UnityEngine.Object.Instantiate(topButton, topTransform.parent);
		if (button == null)
		{
			return null;
		}
		button.name = "Btn_Wake";
		button.onClick = new Button.ButtonClickedEvent();
		// HYPOTHESIS: the lifted code read both anchoredPositions and dropped
		// the vector result; the tooltip specifies a midpoint between the two.
		if (bottomButton != null && bottomButton.transform != null && bottomButton.transform.parent == topTransform.parent)
		{
			RectTransform topRect = topTransform as RectTransform;
			RectTransform bottomRect = bottomButton.transform as RectTransform;
			RectTransform wakeRect = button.transform as RectTransform;
			if (topRect != null && bottomRect != null && wakeRect != null)
			{
				wakeRect.anchoredPosition = (topRect.anchoredPosition + bottomRect.anchoredPosition) * 0.5f;
			}
		}
		button.gameObject.SetActive(value: false);
		return button;
	}

	private void Update()
	{
		MassageState state = MassageStateManager.Instance.State;
		bool sleeping = !(state.relaxation < 100f);
		bool talking = isTalking
			|| (ActionOrderManager.Instance != null && ActionOrderManager.Instance.IsConfirming && !M1Massage.CanUndress)
			|| (RageReaction.Instance != null && RageReaction.Instance.IsPlaying);
		bool wakeMode = sleeping && wakeButton != null;
		bool clothesHidden = IsHidden(topButton) && IsHidden(bottomButton);
		bool wakeHidden = wakeButton == null || !wakeButton.gameObject.activeSelf;
		bool clothesVisible = !wakeMode && wakeHidden;
		bool clothesInteractable = !talking && state.relaxation < 100f;
		FadeButton(topButton, clothesVisible, clothesInteractable);
		FadeButton(bottomButton, clothesVisible, clothesInteractable);
		FadeButton(wakeButton, wakeMode && clothesHidden, !talking);
		SetLabel(topLabel, MassageStateManager.Instance.State.arinBraOn ? "clothes_top_remove" : "clothes_top_wear");
		SetLabel(bottomLabel, MassageStateManager.Instance.State.arinPantyOn ? "clothes_bottom_remove" : "clothes_bottom_wear");
		SetLabel(wakeLabel, "clothes_wake");
	}

	private static bool IsHidden(Button button)
	{
		if (button == null)
		{
			return true;
		}
		return !button.gameObject.activeSelf;
	}

	private void FadeButton(Button button, bool visible, bool interactable)
	{
		if (button == null)
		{
			return;
		}
		CanvasGroup canvasGroup = button.GetComponent<CanvasGroup>();
		if (canvasGroup == null)
		{
			canvasGroup = button.gameObject.AddComponent<CanvasGroup>();
		}
		if (visible && !button.gameObject.activeSelf)
		{
			canvasGroup.alpha = 0f;
			button.gameObject.SetActive(value: true);
		}
		if (!button.gameObject.activeSelf)
		{
			return;
		}
		float alpha = canvasGroup.alpha;
		float target = visible ? 1f : 0f;
		float step = Time.deltaTime / buttonFadeDuration;
		float delta = target - alpha;
		// HYPOTHESIS: the step/delta comparison mask was dropped by the lift;
		// compare against the absolute delta so alpha moves toward target.
		if (step < Mathf.Abs(delta))
		{
			canvasGroup.alpha = (delta < 0f ? -1f : 1f) * step + alpha;
		}
		else
		{
			canvasGroup.alpha = target;
		}
		button.interactable = interactable && visible && canvasGroup.alpha >= 1f;
		if (!visible && canvasGroup.alpha <= 0f)
		{
			button.gameObject.SetActive(value: false);
		}
	}

	private static void SetLabel(Text label, string key)
	{
		if (label == null)
		{
			return;
		}
		string text = LanguageManager.GetText(key);
		if (label.text != text)
		{
			label.text = text;
		}
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null && label.font != currentFont)
		{
			label.font = currentFont;
		}
	}

	private void OnWakeButton()
	{
		if (!isTalking && RageReaction.Instance != null)
		{
			MassageState state = MassageStateManager.Instance.State;
			if (!(100f > state.relaxation))
			{
				StartCoroutine(WakeRoutine());
			}
		}
	}

	private IEnumerator WakeRoutine()
	{
		// HYPOTHESIS: the lifted iterator body is a 101-byte prologue whose jump
		// target was lost. The fields and wake arin keys are recovered.
		isTalking = true;
		RageReaction rage = RageReaction.Instance;
		if (rage == null)
		{
			isTalking = false;
			yield break;
		}
		rage.BeginTalk();
		FaceZoom zoom = FaceZoom.Instance;
		int choice = UnityEngine.Random.Range(1, 4);
		int n = 1;
		string arinKey = "wake_" + choice + "_arin_" + n;
		bool hasArin = LanguageManager.GetText(arinKey) != arinKey;
		if (hasArin)
		{
			rage.ClearLines();
			rage.ShowArinLine(arinKey);
			yield return StartleOnCue(rage, zoom);
			WakeUp();
			yield return rage.WaitLine();
			n++;
			while (true)
			{
				arinKey = "wake_" + choice + "_arin_" + n;
				hasArin = LanguageManager.GetText(arinKey) != arinKey;
				if (!hasArin)
				{
					break;
				}
				yield return Say(rage, arin: true, arinKey);
				n++;
			}
		}
		rage.EndTalk();
		isTalking = false;
	}

	private static IEnumerator StartleOnCue(RageReaction rage, FaceZoom zoom)
	{
		yield return null;
		if (rage == null)
		{
			yield break;
		}
		while (!rage.CueReached)
		{
			yield return null;
		}
		BodyPoseController body = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
		if (body != null)
		{
			body.KnockOffTowel();
		}
		if (zoom != null)
		{
			yield return zoom.ZoomOut();
		}
	}

	private void WakeUp()
	{
		MassageState state = MassageStateManager.Instance.State;
		float relaxation = state.relaxation;
		if (state.relaxation > wakeDozeRelaxation)
		{
			relaxation = wakeDozeRelaxation;
		}
		state.relaxation = relaxation;
		if (MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(immediate: false, wakeGaugeDuration);
		}
		if (SleepCutController.Instance != null)
		{
			SleepCutController.Instance.Refresh(restoreTargets: false);
		}
		if (bodyPoseController != null)
		{
			bodyPoseController.RefreshComfortIdle();
		}
	}

	private void OnClothesButton(bool top)
	{
		bool isActive = M1Massage.IsActive;
		if (isTalking)
		{
			return;
		}
		if (isActive)
		{
			if (!M1Massage.CanUndress || !(top ? TopOn : BottomOn))
			{
				return;
			}
			StartCoroutine(M1UndressRoutine(top));
		}
		else
		{
			if (RageReaction.Instance == null)
			{
				return;
			}
			MassageState state = MassageStateManager.Instance.State;
			if (!(state.relaxation < 100f))
			{
				return;
			}
			if (top ? TopOn : BottomOn)
			{
				StartCoroutine(UndressRoutine(top));
			}
			else
			{
				StartCoroutine(WearRoutine(top));
			}
		}
	}

	private IEnumerator UndressRoutine(bool top)
	{
		// HYPOTHESIS: the lifted iterator body is a 101-byte prologue whose jump
		// target was lost. Stage dispatch and the shared success swap follow the
		// recovered stage routines, lastSuccess field and iterator metadata.
		isTalking = true;
		RageReaction rage = RageReaction.Instance;
		if (rage == null)
		{
			isTalking = false;
			yield break;
		}
		string item = top ? "bra" : "panty";
		lastSuccess = false;
		bool sRoute = GetStage() == Stage.Mid && RouteKey == "s";
		rage.BeginTalk();
		if (GetStage() == Stage.Early)
		{
			yield return EarlyRoutine(rage, top, item);
		}
		else if (sRoute)
		{
			yield return SRouteRoutine(rage, top, item);
		}
		else if (GetStage() == Stage.Mid)
		{
			yield return MidRoutine(rage, item);
		}
		else
		{
			yield return LateRoutine(rage, item);
		}
		if (lastSuccess)
		{
			yield return SlideSwap(() => SetClothes(top, on: false));
			ApplyUndressStats();
		}
		rage.EndTalk();
		isTalking = false;
	}

	private IEnumerator M1UndressRoutine(bool top)
	{
		isTalking = true;
		bool success = false;
		float neededM = top ? sRouteBraS : sRoutePantyS;
		Action<bool> done = result => success = result;
		if (M1Massage.Instance != null)
		{
			yield return M1Massage.Instance.Undress(top, neededM, done);
		}
		if (success)
		{
			if (top)
			{
				DataManager dataManager = DataManager.instance;
				if (dataManager != null && dataManager.nowPlayer != null)
				{
					dataManager.nowPlayer.braShownBefore = true;
					EroUnlocks.NipplesSeen();
				}
			}
			SetClothes(top, on: false);
			if (SMMassage.Instance != null)
			{
				SMMassage.Instance.RefreshCutBody();
			}
		}
		isTalking = false;
	}

	private IEnumerator EarlyRoutine(RageReaction rage, bool top, string item)
	{
		// HYPOTHESIS: the lifted iterator body is a prologue whose jump target
		// was lost. Uses the recovered state/stopKey/chance fields, tooltip,
		// GambleRoulette.Roll and early/stop arin keys.
		MassageState state = MassageStateManager.Instance.State;
		string stopKey;
		int chance;
		bool firstAsk = !askedThisSession;
		if (firstAsk)
		{
			askedThisSession = true;
			ShowTip("undress_tip_early");
			yield return Say(rage, arin: true, "undress_intro_first_arin");
		}
		if (top)
		{
			bool braShown = DataManager.instance != null && DataManager.instance.nowPlayer != null && DataManager.instance.nowPlayer.braShownBefore;
			if (braShown)
			{
				stopKey = "undress_stop_bra_seen";
			}
			else
			{
				stopKey = firstAsk ? "undress_stop_bra_new" : "undress_stop_bra_new_2";
			}
		}
		else
		{
			stopKey = "undress_stop_panty";
		}
		chance = Mathf.RoundToInt(earlyMaxChance * state.arousal / 100f);
		if (timeGaugeUI != null)
		{
			timeGaugeUI.ConsumeRealtime(requestCostSeconds);
		}
		yield return Say(rage, arin: true, "undress_huh");
		bool rolledSuccess = false;
		if (gamble != null)
		{
			yield return gamble.Roll(chance);
			rolledSuccess = gamble.LastSuccess;
		}
		else
		{
			rolledSuccess = UnityEngine.Random.value * 100f < chance;
		}
		if (rolledSuccess)
		{
			if (bodyPoseController != null)
			{
				bodyPoseController.PlayFaceOnceThenIdle("Aroused");
			}
			yield return Say(rage, arin: true, firstAsk ? "undress_early_beg_success" : "undress_early_beg_success_2");
			lastSuccess = true;
		}
		else
		{
			state.refusals++;
			state.relaxation = Mathf.Max(0f, state.relaxation - refusalRelaxationLoss);
			if (MassageGaugeUI.Instance != null)
			{
				MassageGaugeUI.Instance.RefreshAll();
			}
			if (bodyPoseController != null)
			{
				bodyPoseController.PlayFaceOnceThenIdle("Reject");
			}
			yield return Say(rage, arin: true, "undress_early_beg_fail");
			yield return Say(rage, arin: true, stopKey);
		}
	}

	private static IEnumerator SayParts(RageReaction rage, bool arin, string key, int from = 1)
	{
		int n = from;
		while (true)
		{
			// HYPOTHESIS: the lift lost the boxed value in the suffix concat;
			// n is the only loop counter and matches the wake multi-part keys.
			string candidate = n == 1 ? key : key + "_" + n;
			if (LanguageManager.GetText(candidate) == candidate)
			{
				yield break;
			}
			yield return Say(rage, arin, candidate);
			n++;
		}
	}

	private IEnumerator MidRoutine(RageReaction rage, string item)
	{
		// HYPOTHESIS: the lifted iterator body is a prologue whose jump target
		// was lost. Thresholds and tooltip semantics are recovered.
		MassageState state = MassageStateManager.Instance.State;
		string route = RouteKey;
		if (timeGaugeUI != null)
		{
			timeGaugeUI.ConsumeRealtime(requestCostSeconds);
		}
		yield return Say(rage, arin: false, "undress_" + route + "_" + item + "_ask");
		if (state.arousal >= midAcceptFrom)
		{
			if (bodyPoseController != null)
			{
				bodyPoseController.PlayFaceOnceThenIdle("Aroused");
			}
			string key = "undress_" + route + "_" + item + "_ok";
			if (LanguageManager.GetText(key) != key)
			{
				yield return Say(rage, arin: true, key);
			}
			lastSuccess = true;
		}
		else
		{
			state.refusals++;
			bool braShown = DataManager.instance != null && DataManager.instance.nowPlayer != null && DataManager.instance.nowPlayer.braShownBefore;
			string stopKey = item == "bra"
				? (braShown ? "undress_stop_bra_seen" : (askedThisSession ? "undress_stop_bra_new_2" : "undress_stop_bra_new"))
				: "undress_stop_panty";
			if (state.arousal < midRageBelow)
			{
				if (MassageGaugeUI.Instance != null)
				{
					MassageGaugeUI.Instance.IncrementRage();
				}
			}
			else
			{
				state.relaxation = Mathf.Max(0f, state.relaxation - refusalRelaxationLoss);
				if (MassageGaugeUI.Instance != null)
				{
					MassageGaugeUI.Instance.RefreshAll();
				}
			}
			if (bodyPoseController != null)
			{
				bodyPoseController.PlayFaceOnceThenIdle("Reject");
			}
			yield return Say(rage, arin: true, stopKey);
		}
	}

	private IEnumerator SRouteRoutine(RageReaction rage, bool top, string item)
	{
		float need = top ? sRouteBraS : sRoutePantyS;
		yield return Say(rage, arin: false, "undress_s_" + item + "_ask");
		DataManager dataManager = DataManager.instance;
		if (dataManager != null && dataManager.nowPlayer != null)
		{
			if (!(dataManager.nowPlayer.s < need))
			{
				if (bodyPoseController != null)
				{
					bodyPoseController.PlayFaceOnceThenIdle("Unsure");
				}
				if (rage != null)
				{
					rage.ClearLines();
					string prefix = "sr_undress_ok_" + item;
					string line = ArinRequest.RandomLine(prefix);
					rage.ShowArinText(line);
					yield return rage.WaitLine();
				}
				lastSuccess = true;
			}
			else
			{
				MassageStateManager manager = MassageStateManager.Instance;
				if (manager != null && manager.State != null)
				{
					manager.State.refusals++;
				}
				if (bodyPoseController != null)
				{
					bodyPoseController.PlayFaceOnceThenIdle("Reject");
				}
				if (rage != null)
				{
					rage.ClearLines();
					string line = ArinRequest.RandomLine("sr_undress_refuse");
					rage.ShowArinText(line);
					yield return rage.WaitLine();
				}
			}
		}
	}

	private IEnumerator LateRoutine(RageReaction rage, string item)
	{
		string route = RouteKey;
		MassageState state = MassageStateManager.Instance.State;
		bool high = !(state.arousal < lateHighArousal);
		yield return Say(rage, arin: false, "undress_" + route + "_" + item + "_ask");
		if (bodyPoseController != null)
		{
			bodyPoseController.PlayFaceOnceThenIdle(high ? "Aroused" : "Normal");
		}
		yield return Say(rage, arin: true, "undress_late_" + (high ? "high" : "low") + "_" + route);
		lastSuccess = true;
	}

	private IEnumerator WearRoutine(bool top)
	{
		RageReaction rage = RageReaction.Instance;
		isTalking = true;
		if (rage == null)
		{
			isTalking = false;
			yield break;
		}
		rage.BeginTalk();
		string item = LanguageManager.GetText(top ? "undress_item_bra" : "undress_item_panty");
		int n = 1;
		while (true)
		{
			// HYPOTHESIS: the lifted code lost the boxed n in both key formats;
			// n is the only loop counter and matches undress_wear_2/6_arin.
			string askPlayer = "undress_wear_" + n + "_player";
			string askArin = "undress_wear_" + n + "_arin";
			string arinText = LanguageManager.GetText(askArin);
			bool hasArin = arinText != askArin;
			string chosenKey = hasArin ? askArin : askPlayer;
			string text = LanguageManager.GetText(chosenKey);
			if (text == chosenKey)
			{
				rage.ClearLines();
				yield return SlideSwap(() => SetClothes(top, on: true));
				break;
			}
			rage.ClearLines();
			string line = LineFormat.Format(LanguageManager.GetText(chosenKey), item);
			if (hasArin)
			{
				rage.ShowArinText(line);
			}
			else
			{
				rage.ShowPlayerText(line);
			}
			yield return rage.WaitLine();
			n++;
		}
		rage.EndTalk();
		isTalking = false;
	}

	private Stage GetStage()
	{
		DataManager dataManager = DataManager.instance;
		if (dataManager == null || dataManager.nowPlayer == null)
		{
			return Stage.Early;
		}
		PlayerData nowPlayer = dataManager.nowPlayer;
		if (nowPlayer.smChoice == 0)
		{
			return Stage.Early;
		}
		float routeValue = nowPlayer.smChoice != 1 ? nowPlayer.m : nowPlayer.s;
		return routeValue < lateRouteValue ? Stage.Mid : Stage.Late;
	}

	private static IEnumerator Say(RageReaction rage, bool arin, string key)
	{
		if (rage == null)
		{
			yield break;
		}
		rage.ClearLines();
		if (arin)
		{
			rage.ShowArinLine(key);
		}
		else
		{
			rage.ShowPlayerLine(key);
		}
		yield return rage.WaitLine();
	}

	private void ShowTip(string key = "undress_tip_early")
	{
		TipToast target = tipToast != null ? tipToast : TipToast.Instance;
		if (target != null)
		{
			target.Show(key);
		}
	}

	private void SetClothes(bool top, bool on)
	{
		if (!top)
		{
			if (faceController == null)
			{
				MassageStateManager.Instance.State.arinPantyOn = on;
			}
			else
			{
				faceController.SetPantyOn(on);
			}
		}
		else if (faceController == null)
		{
			MassageStateManager.Instance.State.arinBraOn = on;
		}
		else
		{
			faceController.SetBraOn(on);
		}
		if (bodyPoseController != null)
		{
			bodyPoseController.ApplyUnderwear();
			bodyPoseController.ApplyArousalBody();
		}
	}

	private void ApplyUndressStats()
	{
		MassageState state = MassageStateManager.Instance.State;
		float relaxation = state.relaxation - relaxationLoss;
		if (relaxation < 0f)
		{
			relaxation = 0f;
		}
		else if (relaxation > 200f)
		{
			relaxation = 200f;
		}
		state.relaxation = relaxation;
		float arousal = FertilityCycle.ScaleArousal(arousalGain) + state.arousal;
		if (arousal < 0f)
		{
			arousal = 0f;
		}
		else if (arousal > 100f)
		{
			arousal = 100f;
		}
		state.arousal = arousal;
		if (MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll();
		}
		if (bodyPoseController != null)
		{
			bodyPoseController.ApplyArousalBody();
			bodyPoseController.RefreshComfortIdle();
		}
	}

	private IEnumerator SlideSwap(Action swap)
	{
		RectTransform face = uiManager != null ? uiManager.FaceTransform : null;
		RectTransform body = bodyCut;
		Vector2 faceHome = face != null ? face.anchoredPosition : Vector2.zero;
		Vector2 bodyHome = body != null ? body.anchoredPosition : Vector2.zero;
		float outTotal = slideStagger + slideOutDuration;
		float t = 0f;
		while (outTotal > t)
		{
			float p = Mathf.Clamp01(t / slideOutDuration);
			Place(face, faceHome, faceOutOffset, p * p);
			float p2 = Mathf.Clamp01((t - slideStagger) / slideOutDuration);
			Place(body, bodyHome, bodyOutOffset, p2 * p2);
			yield return null;
			t += Time.deltaTime;
		}
		Place(face, faceHome, faceOutOffset, 1f);
		Place(body, bodyHome, bodyOutOffset, 1f);
		if (swap != null)
		{
			swap();
		}
		if (slideHoldDuration > 0f)
		{
			yield return new WaitForSeconds(slideHoldDuration);
		}
		float inTotal = slideStagger + slideInDuration;
		t = 0f;
		while (inTotal > t)
		{
			float p = Mathf.Clamp01(t / slideInDuration);
			float bodyAmount = 1f - EaseOut(p);
			Place(body, bodyHome, bodyOutOffset, bodyAmount);
			float p2 = Mathf.Clamp01((t - slideStagger) / slideInDuration);
			float faceAmount = 1f - EaseOut(p2);
			Place(face, faceHome, faceOutOffset, faceAmount);
			yield return null;
			t += Time.deltaTime;
		}
		Place(face, faceHome, faceOutOffset, 0f);
		Place(body, bodyHome, bodyOutOffset, 0f);
	}

	private static void Place(RectTransform rect, Vector2 home, Vector2 offset, float amount)
	{
		if (rect != null)
		{
			// HYPOTHESIS: the lifted body's vector arithmetic operand was lost.
			rect.anchoredPosition = home + offset * amount;
		}
	}

	private static float Progress(float t, float delay, float duration)
	{
		float value = (t - delay) / duration;
		if (value < 0f)
		{
			return 0f;
		}
		if (value > 1f)
		{
			return 1f;
		}
		return value;
	}

	private static float EaseIn(float p)
	{
		return p * p;
	}

	private static float EaseOut(float p)
	{
		float inv = 1f - p;
		return 1f - inv * inv * inv;
	}

	public OptionButtons()
	{
		wakeGaugeDuration = 1f;
		buttonFadeDuration = 0.25f;
		requestCostSeconds = 20f;
		earlyMaxChance = 50f;
		midRageBelow = 40f;
		midAcceptFrom = 70f;
		lateRouteValue = 100f;
		lateHighArousal = 50f;
		sRouteBraS = 40f;
		sRoutePantyS = 60f;
		relaxationLoss = 10f;
		refusalRelaxationLoss = 5f;
		arousalGain = 15f;
		faceOutOffset = new Vector2(-700f, 0f);
		bodyOutOffset = new Vector2(-1300f, 0f);
		slideOutDuration = 0.35f;
		slideInDuration = 0.5f;
		slideStagger = 0.12f;
		slideHoldDuration = 0.25f;
	}
}
