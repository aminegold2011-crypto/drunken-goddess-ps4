using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class RageReaction : MonoBehaviour
{
	[Header("References")]
	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private UIManager uiManager;

	[Header("Talk Bubbles")]
	[SerializeField]
	private Text playerText;

	[SerializeField]
	private Text arinText;

	[Tooltip("Minimum seconds a line stays (typing included)")]
	[SerializeField]
	private float minLineDuration = 2.2f;

	[Tooltip("Extra seconds per character of the line")]
	[SerializeField]
	private float secondsPerCharacter = 0.06f;

	[Tooltip("Characters typed per second when a line appears")]
	[SerializeField]
	private float typingSpeed = 40f;

	[Tooltip("Seconds typing stops at each '#' in a line (the '#' itself is not shown)")]
	[SerializeField]
	private float hashPauseSeconds = 0.5f;

	[Tooltip("Seconds for a line to fade out when cleared")]
	[SerializeField]
	private float lineFadeOutDuration = 0.25f;

	[Tooltip("A line too long for its bubble is shown in a smaller font, down to this size")]
	[SerializeField]
	private int minBubbleFontSize = 18;

	[Header("Choices")]
	[SerializeField]
	private GameObject choicePanel;

	[SerializeField]
	private Button strongButton;

	[SerializeField]
	private Text strongText;

	[SerializeField]
	private Button weakButton;

	[SerializeField]
	private Text weakText;

	[Tooltip("Gap between the top choice button and the question shown above the choices (e.g. \"How should I say it?\")")]
	[SerializeField]
	private float choiceTitleGap = 20f;

	[Header("Annoyed")]
	[Tooltip("Body animation played on pose 1 while she is annoyed (skipped if missing)")]
	[SerializeField]
	private string pose1BodyAnnoyedAnimation = "Annoyed";

	[Header("Shake")]
	[Tooltip("UI rects shaken when she gets angry (e.g. Face panel, main screen)")]
	[SerializeField]
	private RectTransform[] shakeTargets;

	[SerializeField]
	private float shakeDuration = 0.4f;

	[SerializeField]
	private float shakeAmount = 15f;

	[Header("S/M")]
	[SerializeField]
	private float highArousalThreshold = 60f;

	[SerializeField]
	private float smGain = 1f;

	private int chosen;

	private int lastLineLength;

	private int lastLinePauses;

	private float lastLineSlowSeconds;

	private readonly Dictionary<Text, Coroutine> lineRoutines;

	private readonly Dictionary<Text, float> lineBaseAlphas;

	private readonly Dictionary<Text, int> lineBaseFontSizes;

	private bool faceReleasePending;

	private readonly List<Button> extraChoiceButtons;

	private Text choiceTitle;

	private float lastLineVoiceSeconds;

	private AudioSource voice;

	private AudioClip lastReaction;

	private string arinLineKey;

	private BubbleLine cueLine;

	private readonly HashSet<Text> fadingLines;

	public static RageReaction Instance { get; private set; }

	public bool IsPlaying { get; private set; }

	public static string RejectedPart { get; set; }

	public bool IsUILocked { get; private set; }

	public bool LastChoiceIsFirst { get; private set; }

	public int LastChoiceIndex { get; private set; }

	public bool IsChoosing => choicePanel != null && choicePanel.activeSelf;

	public string Pose1BodyAnnoyedAnimation => pose1BodyAnnoyedAnimation;

	public Text PlayerText => playerText;

	public Text ArinText => arinText;

	public float LastLineDuration
	{
		get
		{
			float num = (float)lastLineLength * secondsPerCharacter;
			float num2 = num + minLineDuration;
			float num3 = num2 + (float)lastLinePauses * hashPauseSeconds;
			float num4 = lastLineVoiceSeconds > 0f ? lastLineVoiceSeconds + 0.3f : 0f;
			float num5 = num3 + lastLineSlowSeconds;
			if (num5 < num4)
			{
				num5 = num4;
			}
			return num5;
		}
	}

	public bool CueReached { get; private set; }

	public int CuesReached { get; private set; }

	public bool IsPlayerLineShown => playerText != null && !string.IsNullOrEmpty(playerText.text) && !fadingLines.Contains(playerText);

	private void Awake()
	{
		Instance = this;
		if (strongButton != null)
		{
			strongButton.onClick.AddListener(() =>
			{
				chosen = 1;
			});
		}
		if (weakButton != null)
		{
			weakButton.onClick.AddListener(() =>
			{
				chosen = 2;
			});
		}
		if (choicePanel != null)
		{
			choicePanel.SetActive(false);
		}
		ClearLine(playerText, instant: true);
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Update()
	{
		if (!faceReleasePending || IsPlaying || (choicePanel != null && choicePanel.activeSelf))
		{
			return;
		}
		// HYPOTHESIS: Cpp2IL erased the two guarded property reads (@180502690 and
		// @1805026D0); the surviving guard shape matches ArinRequest.IsSaying and
		// MassageEnding.IsPlaying (release waits while either is still active).
		if (ArinRequest.Instance != null && ArinRequest.Instance.IsSaying)
		{
			return;
		}
		if (MassageEnding.Instance != null && MassageEnding.Instance.IsPlaying)
		{
			return;
		}
		ReleaseDialogueFace();
	}

	public void ReleaseDialogueFace()
	{
		faceReleasePending = false;
		if (bodyPoseController != null)
		{
			bodyPoseController.EndDialogueFace();
		}
	}

	public static string GetMassageContext(string part)
	{
		if (part == "chest")
		{
			return "chest";
		}
		if (part == "butt")
		{
			return "butt";
		}
		if (part == "groin" || part == "pelvis")
		{
			return "groin";
		}
		return "massage";
	}

	// HYPOTHESIS: Cpp2IL lost the whole Play state-machine body (invalid jump target
	// 0x1805A73E8, code size 32). Only the state-machine local names (state, part,
	// angryKey, isStrong, convo, n) and the outer stub survive. The flow below is a
	// best-effort reconstruction from the surviving helpers/fields: PlayAngryText,
	// PickAngryKey (withPart filter for "{0}" part lines), AskChoice/AskChoiceText
	// (sets LastChoiceIsFirst), ShowLineText/WaitLine, Finish, highArousalThreshold/smGain
	// ([Header("S/M")]), the "part_"+key lookup convention and the voice keys
	// rage_strong_low_N / rage_strong_high_N / rage_weak_N from VoiceReferenceReel.
	public IEnumerator Play(string context, string openingPlayerLineKey = null, bool lockUI = false)
	{
		MassageState state = MassageStateManager.Instance != null ? MassageStateManager.Instance.State : null;
		string part = string.IsNullOrEmpty(RejectedPart) ? "" : LanguageManager.GetText("part_" + RejectedPart);
		string angryKey = PickAngryKey(!string.IsNullOrEmpty(part));
		string angryLine = LanguageManager.GetText(angryKey);
		if (!string.IsNullOrEmpty(part) && angryLine.Contains("{0}"))
		{
			angryLine = string.Format(angryLine, part);
		}
		BeginTalk();
		if (!string.IsNullOrEmpty(openingPlayerLineKey))
		{
			ShowPlayerLine(openingPlayerLineKey);
			yield return WaitLine();
		}
		yield return PlayAngryText(context, angryLine);
		// HYPOTHESIS: the original asked a two-option strong/weak answer via AskChoice
		// (AskChoiceText is otherwise unused in the recovered IL and sets
		// LastChoiceIsFirst). The language keys "rage_strong"/"rage_weak" are inferred,
		// not recovered.
		yield return AskChoice("rage_strong", "rage_weak");
		bool isStrong = LastChoiceIsFirst;
		string convo;
		if (isStrong)
		{
			convo = (state != null && state.arousal >= highArousalThreshold) ? "rage_strong_high" : "rage_strong_low";
		}
		else
		{
			convo = "rage_weak";
		}
		for (int n = 1; ; n++)
		{
			string lineKey = convo + "_" + n;
			string lineText = LanguageManager.GetText(lineKey);
			if (lineText == lineKey)
			{
				break;
			}
			ShowLineText(arinText, lineText);
			yield return WaitLine();
		}
		// HYPOTHESIS: [Header("S/M")] highArousalThreshold/smGain are only referenced by
		// the lost Play body; mirror ArinRequest/PartCondition (AddM + UpdateSM at high
		// arousal) with strong -> AddS, weak -> AddM.
		if (state != null && state.arousal >= highArousalThreshold && smGain > 0f && DataManager.instance != null && DataManager.instance.nowPlayer != null)
		{
			if (isStrong)
			{
				DataManager.instance.nowPlayer.AddS(smGain);
			}
			else
			{
				DataManager.instance.nowPlayer.AddM(smGain);
			}
			if (uiManager != null)
			{
				uiManager.UpdateSM();
			}
		}
		// HYPOTHESIS: lockUI=true keeps the UI/targets locked (SleepCutController passes
		// true); the default false unlocks through Finish at the end of the scene.
		Finish(unlockUI: !lockUI);
	}

	private static string PickAngryKey(bool withPart)
	{
		List<string> list = new List<string>();
		for (int i = 1; ; i++)
		{
			string key = $"rage_angry_{i}";
			string text = LanguageManager.GetText(key);
			if (text == key)
			{
				break;
			}
			if (withPart || !text.Contains("{0}"))
			{
				list.Add(key);
			}
		}
		if (list.Count > 0)
		{
			return list[UnityEngine.Random.Range(0, list.Count)];
		}
		return "rage_angry_1";
	}

	public IEnumerator PlayAngry(string context, string lineKey)
	{
		string line = LanguageManager.GetText(lineKey);
		return PlayAngryText(context, line);
	}

	private IEnumerator PlayAngryText(string context, string line)
	{
		MassageStateManager manager = MassageStateManager.Instance;
		if (manager != null)
		{
			MassageState state = manager.State;
			if (state != null)
			{
				state.lastRageContext = context;
				state.lastActionRejected = true;
				if (MassageGaugeUI.Instance != null)
				{
					MassageGaugeUI.Instance.IncrementRage();
				}
				if (bodyPoseController != null)
				{
					bodyPoseController.PlayAnnoyed(pose1BodyAnnoyedAnimation);
				}
				StartCoroutine(Shake());
				ClearLine(playerText);
				ShowLineText(arinText, line);
				yield return WaitLine();
			}
		}
	}

	public void BeginTalk()
	{
		IsPlaying = true;
		SetUILocked(true);
	}

	public void EndTalk()
	{
		Finish(true);
	}

	private void Finish(bool unlockUI)
	{
		if (bodyPoseController != null && !MassageStateManager.Instance.State.IsRageOver)
		{
			bodyPoseController.StopAnnoyed();
		}
		ClearLine(playerText);
		ClearLine(arinText);
		IsPlaying = false;
		if (unlockUI && !MassageStateManager.Instance.State.IsSessionOver)
		{
			SetUILocked(false);
		}
	}

	public void SetUILocked(bool locked)
	{
		IsUILocked = locked;
		if (!locked)
		{
			if (bodyPoseController != null)
			{
				bodyPoseController.ShowCurrentTargets();
			}
		}
		else
		{
			if (bodyPoseController != null)
			{
				bodyPoseController.HideCurrentTargets();
			}
			if (ActionListPanel.Instance != null)
			{
				ActionListPanel.Instance.Hide();
			}
		}
		if (uiManager != null)
		{
			uiManager.SetNextButtonLocked(locked);
		}
	}

	public IEnumerator AskChoice(string firstKey, string secondKey)
	{
		string firstText = LanguageManager.GetText(firstKey);
		string secondText = LanguageManager.GetText(secondKey);
		return AskChoiceText(firstText, secondText);
	}

	public IEnumerator AskChoiceText(string firstText, string secondText)
	{
		chosen = 0;
		SetChoiceText(strongText, firstText);
		SetChoiceText(weakText, secondText);
		if (choicePanel != null)
		{
			choicePanel.SetActive(true);
			while (chosen == 0)
			{
				yield return null;
			}
			choicePanel.SetActive(false);
		}
		else
		{
			chosen = 2;
		}
		LastChoiceIsFirst = chosen == 1;
	}

	public IEnumerator AskChoicesText(IList<string> texts, string title = null)
	{
		if (texts == null)
		{
			yield break;
		}
		LastChoiceIndex = texts.Count - 1;
		if (texts.Count == 0 || choicePanel == null || strongButton == null || weakButton == null)
		{
			yield break;
		}
		RectTransform column = strongButton.transform.parent as RectTransform;
		ShowChoiceTitle(column, title);
		VerticalLayoutGroup layoutGroup = column != null ? column.GetComponent<VerticalLayoutGroup>() : null;
		Vector2 columnSize = column != null ? column.sizeDelta : default(Vector2);
		List<Button> list = new List<Button> { strongButton, weakButton };
		while (list.Count < texts.Count)
		{
			int index = list.Count;
			if (extraChoiceButtons.Count < list.Count - 1)
			{
				Button extra = Instantiate(strongButton, column);
				extra.name = $"Btn_Choice{index + 1}";
				int choice = index + 1;
				extra.onClick.AddListener(() =>
				{
					chosen = choice;
				});
				extraChoiceButtons.Add(extra);
			}
			list.Add(extraChoiceButtons[index - 2]);
		}
		for (int i = 0; i < list.Count; i++)
		{
			Button button = list[i];
			button.gameObject.SetActive(i < texts.Count);
			if (i < texts.Count)
			{
				SetChoiceText(button.GetComponentInChildren<Text>(), texts[i]);
			}
		}
		foreach (Button extra in extraChoiceButtons)
		{
			if (!list.Contains(extra))
			{
				extra.gameObject.SetActive(false);
			}
		}
		if (column != null)
		{
			// HYPOTHESIS: Cpp2IL erased the Vector2 height expression (the column,
			// layoutGroup, texts and columnSize locals survive). Reconstructed as the
			// saved height plus one row (template button height + layout spacing) per
			// option beyond the two base buttons.
			RectTransform template = strongButton.transform as RectTransform;
			float rowHeight = template != null ? template.rect.height : 0f;
			float spacing = layoutGroup != null ? layoutGroup.spacing : 0f;
			column.sizeDelta = new Vector2(columnSize.x, columnSize.y + (float)(texts.Count - 2) * (rowHeight + spacing));
		}
		chosen = 0;
		if (choicePanel != null)
		{
			choicePanel.SetActive(true);
			while (chosen == 0)
			{
				yield return null;
			}
			choicePanel.SetActive(false);
		}
		if (choiceTitle != null)
		{
			choiceTitle.gameObject.SetActive(false);
		}
		LastChoiceIndex = chosen - 1;
		foreach (Button extra in extraChoiceButtons)
		{
			extra.gameObject.SetActive(false);
		}
		strongButton.gameObject.SetActive(true);
		weakButton.gameObject.SetActive(true);
		if (column != null)
		{
			column.sizeDelta = columnSize;
		}
	}

	private void ShowChoiceTitle(RectTransform column, string title)
	{
		if (string.IsNullOrEmpty(title) || column == null)
		{
			if (choiceTitle != null)
			{
				choiceTitle.gameObject.SetActive(false);
			}
			return;
		}
		if (choiceTitle == null)
		{
			GameObject go = new GameObject("ChoiceTitle", typeof(RectTransform), typeof(Text), typeof(LayoutElement));
			go.GetComponent<LayoutElement>().ignoreLayout = true;
			RectTransform rect = (RectTransform)go.transform;
			rect.SetParent(column, false);
			// HYPOTHESIS: Cpp2IL erased the Vector2 struct used for anchors and pivot;
			// Vector2.one (top-right) matches a title parked above the choice column.
			rect.anchorMax = Vector2.one;
			rect.anchorMin = Vector2.one;
			rect.pivot = Vector2.one;
			choiceTitle = go.GetComponent<Text>();
			Text source = strongText != null ? strongText : (strongButton != null ? strongButton.GetComponentInChildren<Text>() : null);
			if (source != null)
			{
				choiceTitle.font = source.font;
				choiceTitle.fontSize = source.fontSize;
			}
			choiceTitle.alignment = TextAnchor.LowerCenter;
			choiceTitle.horizontalOverflow = HorizontalWrapMode.Wrap;
			choiceTitle.verticalOverflow = VerticalWrapMode.Overflow;
			Outline outline = go.AddComponent<Outline>();
			// HYPOTHESIS: Cpp2IL erased effectColor and effectDistance; black and
			// (1, -2) match the surviving -2 constant and usual outline defaults.
			outline.effectColor = Color.black;
			outline.effectDistance = new Vector2(1f, -2f);
		}
		RectTransform titleRect = choiceTitle.rectTransform;
		// HYPOTHESIS: Cpp2IL erased the Vector2 constructor pairs; column.rect.width
		// and fontSize * 1.5f survive as scalars for the title size, 0 and
		// choiceTitleGap for its anchored position.
		titleRect.sizeDelta = new Vector2(column.rect.width, choiceTitle.fontSize * 1.5f);
		titleRect.anchoredPosition = new Vector2(0f, choiceTitleGap);
		titleRect.SetAsLastSibling();
		SetChoiceText(choiceTitle, title);
		choiceTitle.gameObject.SetActive(true);
	}

	private static void SetChoiceText(Text text, string value)
	{
		if (text != null)
		{
			text.text = value;
			Font font = LanguageManager.GetCurrentFont();
			if (font != null)
			{
				text.font = font;
			}
		}
	}

	public IEnumerator WaitLine()
	{
		yield return new WaitForSeconds(LastLineDuration);
	}

	public void ShowArinLine(string key)
	{
		string line = LanguageManager.GetText(key);
		ShowLineText(arinText, line);
	}

	public void ShowArinText(string line)
	{
		ShowLineText(arinText, line);
	}

	public void ShowPlayerLine(string key)
	{
		string line = LanguageManager.GetText(key);
		ShowLineText(playerText, line);
	}

	public void ShowPlayerText(string line)
	{
		ShowLineText(playerText, line);
	}

	public void ClearPlayerLine()
	{
		ClearLine(playerText);
	}

	public void SetPlayerTextInstant(string line)
	{
		if (playerText != null)
		{
			StopLineRoutine(playerText);
			SetAlpha(playerText, GetBaseAlpha(playerText));
			playerText.fontSize = GetBaseFontSize(playerText);
			Font font = LanguageManager.GetCurrentFont();
			if (font != null)
			{
				playerText.font = font;
			}
			playerText.text = line;
		}
	}

	public void CutArinLine()
	{
		if (arinText != null)
		{
			if (voice != null)
			{
				voice.Stop();
			}
			StopLineRoutine(arinText);
			if (!string.IsNullOrEmpty(arinText.text))
			{
				arinText.text = arinText.text.TrimEnd() + "—";
			}
		}
	}

	public void ClearLines()
	{
		ClearLine(playerText);
		ClearLine(arinText);
	}

	private IEnumerator Shake()
	{
		if (shakeTargets == null || shakeTargets.Length == 0)
		{
			yield break;
		}
		Vector2[] origins = new Vector2[shakeTargets.Length];
		for (int i = 0; i < shakeTargets.Length; i++)
		{
			if (shakeTargets[i] != null)
			{
				origins[i] = shakeTargets[i].anchoredPosition;
			}
		}
		float elapsed = 0f;
		while (elapsed < shakeDuration)
		{
			// HYPOTHESIS: Cpp2IL erased the Mathf.Sin call (@1803B1560) and the
			// attenuation expression; 60f, linear decay and the horizontal offset are
			// inferred from the surviving elapsed * 60f and shakeAmount loads.
			float offset = Mathf.Sin(elapsed * 60f) * shakeAmount * (1f - elapsed / shakeDuration);
			for (int j = 0; j < shakeTargets.Length; j++)
			{
				if (shakeTargets[j] != null)
				{
					shakeTargets[j].anchoredPosition = origins[j] + new Vector2(offset, 0f);
				}
			}
			yield return null;
			elapsed += Time.deltaTime;
		}
		for (int k = 0; k < shakeTargets.Length; k++)
		{
			if (shakeTargets[k] != null)
			{
				shakeTargets[k].anchoredPosition = origins[k];
			}
		}
	}

	private void PlayArinVoice(string key)
	{
		if (voice == null)
		{
			SoundManager soundManager = UnityEngine.Object.FindFirstObjectByType<SoundManager>();
			if (soundManager != null)
			{
				voice = soundManager.Voice;
			}
		}
		if (voice == null)
		{
			return;
		}
		voice.Stop();
		if (!string.IsNullOrEmpty(key))
		{
			AudioClip clip = Resources.Load<AudioClip>("Voice/Massage/" + key);
			if (clip == null)
			{
				clip = PickReaction(key);
			}
			if (clip != null)
			{
				// HYPOTHESIS: Cpp2IL erased the AudioSource clip setter call
				// (@181B31120); assigning the resolved clip before Play() is the only
				// consistent order.
				voice.clip = clip;
				voice.Play();
				lastLineVoiceSeconds = clip.length;
			}
		}
	}

	private AudioClip PickReaction(string folder)
	{
		AudioClip[] clips = Resources.LoadAll<AudioClip>("Voice/Reaction/" + folder);
		if (clips.Length == 0)
		{
			return null;
		}
		int index = UnityEngine.Random.Range(0, clips.Length);
		AudioClip clip = clips[index];
		if (clip == lastReaction && clips.Length > 1)
		{
			int current = Array.IndexOf(clips, clip);
			int next = UnityEngine.Random.Range(0, clips.Length - 1) + 1 + current;
			clip = clips[next % clips.Length];
		}
		lastReaction = clip;
		return clip;
	}

	private void PlayArinCueVoice()
	{
		if (voice != null && !string.IsNullOrEmpty(arinLineKey))
		{
			AudioClip clip = PickReaction(arinLineKey + "_cue");
			if (clip != null)
			{
				voice.Stop();
				// HYPOTHESIS: same erased clip setter as PlayArinVoice (@181B31120).
				voice.clip = clip;
				voice.Play();
			}
		}
	}

	private void ShowLine(Text text, string key)
	{
		string line = LanguageManager.GetText(key);
		ShowLineText(text, line);
	}

	private void ShowLineText(Text text, string line)
	{
		if (text == null)
		{
			return;
		}
		lastLineVoiceSeconds = 0f;
		BubbleLine bubbleLine = new BubbleLine(line);
		if (text == arinText)
		{
			string key = LanguageManager.FindRecentKey(line);
			faceReleasePending = false;
			if (bodyPoseController != null)
			{
				bodyPoseController.PlayDialogueFace(key);
				// HYPOTHESIS: Cpp2IL erased the Count load (@180002430) passed as the
				// stage count; bubbleLine.Faces.Count is the matching per-line source.
				bodyPoseController.BeginFaceStages(key, bubbleLine.Faces.Count);
			}
			arinLineKey = key;
			PlayArinVoice(key);
		}
		StopLineRoutine(text);
		SetAlpha(text, GetBaseAlpha(text));
		Font font = LanguageManager.GetCurrentFont();
		if (font != null)
		{
			text.font = font;
		}
		text.supportRichText = true;
		Rect rect = text.rectTransform.rect;
		text.fontSize = GetBaseFontSize(text);
		while (text.fontSize > minBubbleFontSize)
		{
			TextGenerationSettings settings = text.GetGenerationSettings(rect.size);
			TextGenerator generator = text.cachedTextGeneratorForLayout;
			string fitted = bubbleLine.Build(bubbleLine.Length, text.fontSize);
			if (rect.height >= generator.GetPreferredHeight(fitted, settings) / text.pixelsPerUnit)
			{
				break;
			}
			text.fontSize--;
		}
		lastLineLength = bubbleLine.Length;
		lastLinePauses = bubbleLine.PauseCount;
		float speed = Mathf.Max(1f, typingSpeed);
		cueLine = bubbleLine;
		lastLineSlowSeconds = (float)bubbleLine.SlowCount * 1.5f / speed;
		CueReached = false;
		CuesReached = 0;
		lineRoutines[text] = StartCoroutine(TypeLine(text, bubbleLine));
	}

	private IEnumerator TypeLine(Text text, BubbleLine line)
	{
		int fontSize = text.fontSize;
		float speed = Mathf.Max(1f, typingSpeed);
		float budget = 0f;
		int shown = 0;
		int nextPause = 0;
		float charSeconds = 1f / speed;
		int nextFace = 0;
		text.text = "";
		while (true)
		{
			if (shown >= line.Length)
			{
				text.text = line.Build(line.Length, fontSize);
				nextFace = AdvanceFaces(text, line, shown, nextFace);
				if (line == cueLine)
				{
					CueReached = true;
					CuesReached = line.Cues.Count;
				}
				lineRoutines.Remove(text);
				yield break;
			}
			if (nextPause < line.PauseCount && shown >= line.Pauses[nextPause])
			{
				nextPause++;
				yield return new WaitForSeconds(hashPauseSeconds);
				budget = 0f;
				continue;
			}
			if (line == cueLine)
			{
				while (CuesReached < line.Cues.Count && shown >= line.Cues[CuesReached])
				{
					CuesReached++;
					if (text == arinText)
					{
						PlayArinCueVoice();
					}
				}
				if (CuesReached > 0)
				{
					CueReached = true;
				}
			}
			nextFace = AdvanceFaces(text, line, shown, nextFace);
			budget += Time.deltaTime;
			int prevShown = shown;
			while (shown < line.Length)
			{
				if (nextPause < line.PauseCount && shown >= line.Pauses[nextPause])
				{
					break;
				}
				float cost = charSeconds * (line.IsSlow(shown) ? 2.5f : 1f);
				if (cost > budget)
				{
					break;
				}
				shown++;
				budget -= cost;
			}
			if (shown != prevShown)
			{
				text.text = line.Build(shown, fontSize);
			}
			yield return null;
		}
	}

	private int AdvanceFaces(Text text, BubbleLine line, int shown, int next)
	{
		if (line != null)
		{
			while (next < line.Faces.Count && shown >= line.Faces[next])
			{
				next++;
				if (text == arinText && bodyPoseController != null)
				{
					bodyPoseController.NextFaceStage();
				}
			}
		}
		return next;
	}

	private void ClearLine(Text text, bool instant = false)
	{
		if (text == null)
		{
			return;
		}
		if (text == arinText)
		{
			faceReleasePending = true;
			if (voice != null)
			{
				voice.Stop();
			}
		}
		StopLineRoutine(text);
		if (!instant && lineFadeOutDuration > 0f && !string.IsNullOrEmpty(text.text))
		{
			lineRoutines[text] = StartCoroutine(FadeOutLine(text));
			return;
		}
		text.text = "";
		SetAlpha(text, GetBaseAlpha(text));
	}

	private IEnumerator FadeOutLine(Text text)
	{
		float baseAlpha = GetBaseAlpha(text);
		fadingLines.Add(text);
		float t = 0f;
		while (t < lineFadeOutDuration)
		{
			if (text != null)
			{
				// HYPOTHESIS: Cpp2IL erased the alpha expression; a linear fade from
				// the stored base alpha to zero is inferred.
				Color color = text.color;
				color.a = baseAlpha * (1f - t / lineFadeOutDuration);
				text.color = color;
			}
			yield return null;
			t += Time.deltaTime;
		}
		if (text != null)
		{
			text.text = "";
			Color color2 = text.color;
			color2.a = baseAlpha;
			text.color = color2;
		}
		lineRoutines.Remove(text);
		fadingLines.Remove(text);
	}

	private void StopLineRoutine(Text text)
	{
		fadingLines.Remove(text);
		if (lineRoutines.TryGetValue(text, out Coroutine routine))
		{
			if (routine != null)
			{
				StopCoroutine(routine);
			}
			lineRoutines.Remove(text);
		}
	}

	private int GetBaseFontSize(Text text)
	{
		if (lineBaseFontSizes.TryGetValue(text, out int size))
		{
			return size;
		}
		int fontSize = text.fontSize;
		lineBaseFontSizes[text] = fontSize;
		return fontSize;
	}

	private void FitFontSize(Text text, BubbleLine line)
	{
		Rect rect = text.rectTransform.rect;
		text.fontSize = GetBaseFontSize(text);
		while (text.fontSize > minBubbleFontSize)
		{
			TextGenerationSettings settings = text.GetGenerationSettings(rect.size);
			TextGenerator generator = text.cachedTextGeneratorForLayout;
			string fitted = line.Build(line.Length, text.fontSize);
			if (rect.height >= generator.GetPreferredHeight(fitted, settings) / text.pixelsPerUnit)
			{
				break;
			}
			text.fontSize--;
		}
	}

	private float GetBaseAlpha(Text text)
	{
		if (!lineBaseAlphas.TryGetValue(text, out float alpha))
		{
			Color color = text.color;
			alpha = color.a;
			lineBaseAlphas[text] = alpha;
		}
		return alpha;
	}

	private static void SetAlpha(Text text, float alpha)
	{
		Color color = text.color;
		color.a = alpha;
		text.color = color;
	}

	public RageReaction()
	{
		lineRoutines = new Dictionary<Text, Coroutine>();
		lineBaseAlphas = new Dictionary<Text, float>();
		lineBaseFontSizes = new Dictionary<Text, int>();
		extraChoiceButtons = new List<Button>();
		fadingLines = new HashSet<Text>();
	}
}
