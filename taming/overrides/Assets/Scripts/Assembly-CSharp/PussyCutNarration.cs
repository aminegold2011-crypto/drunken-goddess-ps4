using System;
using UnityEngine;
using UnityEngine.UI;

public class PussyCutNarration : MonoBehaviour
{
	private const float FadeSpeed = 6f;

	private const float CheckInterval = 0.3f;

	private FaceController face;

	private Text arinText;

	private Text narration;

	private CanvasGroup group;

	private string stateKey;

	private float checkTimer;

	private UIManager ui;

	public void Init(FaceController owner)
	{
		face = owner;
		Action value = RefreshText;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = RefreshText;
		LanguageManager.OnLanguageChanged -= value;
	}

	private void Update()
	{
		if (narration == null && !Build())
		{
			return;
		}
		float deltaTime = Time.deltaTime;
		if (!(0f < (checkTimer -= deltaTime)))
		{
			checkTimer = 0.3f;
			string text = ResolveState();
			if (text != stateKey)
			{
				stateKey = text;
				RefreshText();
			}
		}
		string text2 = arinText.text;
		bool flag = !string.IsNullOrEmpty(text2) || (RageReaction.Instance != null && RageReaction.Instance.IsPlaying);
		if (ui == null)
		{
			ui = UnityEngine.Object.FindFirstObjectByType<UIManager>();
		}
		bool flag4 = ui != null && ui.IsChangingPose;
		float target = ((face != null && face.PussyShown && !flag && !flag4) ? 1f : 0f);
		float alpha = group.alpha;
		float step = Time.deltaTime * 6f;
		float diff = target - alpha;
		// HYPOTHESIS: the native float compare at IL_02d3-IL_02ec was lost by Cpp2IL;
		// the structure matches Mathf.MoveTowards (step toward target, snap when within step).
		float alpha2;
		if (Mathf.Abs(diff) > step)
		{
			float sign = (diff < 0f) ? -1f : 1f;
			alpha2 = alpha + sign * step;
		}
		else
		{
			alpha2 = target;
		}
		group.alpha = alpha2;
	}

	private bool Build()
	{
		if (RageReaction.Instance == null)
		{
			return false;
		}
		RageReaction rage = RageReaction.Instance;
		// Uses the public RageReaction.ArinText property (backed by private arinText).
		if (rage.ArinText == null)
		{
			return false;
		}
		arinText = rage.ArinText;
		GameObject gameObject = new GameObject("PussyNarration", typeof(RectTransform), typeof(CanvasGroup), typeof(Text));
		RectTransform rectTransform = arinText.rectTransform;
		if (rectTransform != null)
		{
			RectTransform rectTransform2 = (RectTransform)gameObject.transform;
			rectTransform2.SetParent(rectTransform.parent, worldPositionStays: false);
			rectTransform2.SetSiblingIndex(rectTransform.GetSiblingIndex() + 1);
			rectTransform2.anchorMin = rectTransform.anchorMin;
			rectTransform2.anchorMax = rectTransform.anchorMax;
			rectTransform2.pivot = rectTransform.pivot;
			rectTransform2.anchoredPosition = rectTransform.anchoredPosition;
			rectTransform2.sizeDelta = rectTransform.sizeDelta;
			narration = gameObject.GetComponent<Text>();
			if (narration != null)
			{
				narration.fontSize = arinText.fontSize;
				narration.alignment = arinText.alignment;
				narration.horizontalOverflow = arinText.horizontalOverflow;
				narration.verticalOverflow = arinText.verticalOverflow;
				narration.lineSpacing = arinText.lineSpacing;
				narration.color = arinText.color;
				narration.supportRichText = true;
				narration.raycastTarget = false;
				group = gameObject.GetComponent<CanvasGroup>();
				if (group != null)
				{
					group.alpha = 0f;
					group.blocksRaycasts = false;
					RefreshText();
					return true;
				}
			}
		}
		return false;
	}

	private void RefreshText()
	{
		if (narration != null)
		{
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				narration.font = currentFont;
			}
			int fontSize = narration.fontSize;
			// HYPOTHESIS: lost call target @1803EDE40 is Mathf.RoundToInt(float).
			int size = Mathf.RoundToInt((float)fontSize * 0.8f);
			string text = LanguageManager.GetText("pussy_state_title");
			string text2 = stateKey ?? "dry";
			string text3 = LanguageManager.GetText("pussy_state_" + text2);
			narration.text = $"<size={size}><i>{text}</i></size>\n{text3}";
		}
	}

	private static string ResolveState()
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		BodyPoseController bodyPoseController = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
		if (massageStateManager == null)
		{
			return null;
		}
		MassageState massageState = massageStateManager.State;
		if (massageState == null)
		{
			return null;
		}
		if (bodyPoseController != null && bodyPoseController.IsAnnoyed)
		{
			return "angry";
		}
		if (massageState.lastActionRejected || (massageState.rageCount > 0 && 30f > massageState.relaxation))
		{
			return "angry";
		}
		if (PartCondition.Instance != null && PartCondition.Instance.AnyInPain)
		{
			return "flinch";
		}
		if (bodyPoseController != null)
		{
			int pussyWetLevel = bodyPoseController.PussyWetLevel;
			if (pussyWetLevel >= 2)
			{
				return "wet2";
			}
			if (pussyWetLevel == 1)
			{
				return "wet1";
			}
		}
		return (massageState.relaxation >= 70f) ? "relaxed" : "dry";
	}
}
