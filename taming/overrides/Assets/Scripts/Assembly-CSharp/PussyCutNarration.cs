using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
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
		//IL_028e: Expected F4, but got I4
		//IL_02df: Unknown result type (might be due to invalid IL or missing references)
		//IL_02e4: Expected Obj, but got Unknown
		//IL_02ec: Invalid comparison between F4 and Obj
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
		bool flag;
		if (!string.IsNullOrEmpty(text2))
		{
			flag = true;
		}
		else if (!(RageReaction.Instance != null))
		{
			flag = false;
		}
		else
		{
			RageReaction rageReaction = RageReaction.Instance;
			flag = rageReaction.IsPlaying;
		}
		if (ui == null)
		{
			UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
			ui = uIManager;
		}
		bool flag2 = ui != null;
		bool flag3 = !flag2;
		bool flag4 = false;
		if (!flag3)
		{
			UIManager uIManager2 = ui;
			flag4 = uIManager2.IsChangingPose;
		}
		float target = ((face != null && face.PussyShown && !flag && !flag4) ? 1f : 0f);
		group.alpha = Mathf.MoveTowards(group.alpha, target, Time.deltaTime * 6f);
	}

	private bool Build()
	{
		if (!(RageReaction.Instance != null))
		{
			return false;
		}
		RageReaction rageReaction = RageReaction.Instance;
		if (!(rageReaction.arinText != null))
		{
			return false;
		}
		arinText = rageReaction.arinText;
		GameObject gameObject = new GameObject("PussyNarration", typeof(RectTransform), typeof(CanvasGroup), typeof(Text));
		RectTransform rectTransform = (RectTransform)gameObject.transform;
		RectTransform source = arinText.rectTransform;
		rectTransform.SetParent(source.parent, worldPositionStays: false);
		rectTransform.SetSiblingIndex(source.GetSiblingIndex() + 1);
		rectTransform.anchorMin = source.anchorMin;
		rectTransform.anchorMax = source.anchorMax;
		rectTransform.pivot = source.pivot;
		rectTransform.anchoredPosition = source.anchoredPosition;
		rectTransform.sizeDelta = source.sizeDelta;
		narration = gameObject.GetComponent<Text>();
		narration.fontSize = arinText.fontSize;
		narration.alignment = arinText.alignment;
		narration.horizontalOverflow = arinText.horizontalOverflow;
		narration.verticalOverflow = arinText.verticalOverflow;
		narration.lineSpacing = arinText.lineSpacing;
		narration.color = arinText.color;
		narration.supportRichText = true;
		narration.raycastTarget = false;
		group = gameObject.GetComponent<CanvasGroup>();
		group.alpha = 0f;
		group.blocksRaycasts = false;
		RefreshText();
		return true;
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
			// Cpp2IL lost the Mathf.RoundToInt call at @1803EDE40 before the int boxing.
			int arg = Mathf.RoundToInt((float)fontSize * 0.8f);
			string text = LanguageManager.GetText("pussy_state_title");
			string text2 = stateKey;
			if (stateKey == null)
			{
				text2 = "dry";
			}
			string key = "pussy_state_" + text2;
			string text3 = LanguageManager.GetText(key);
			string text4 = $"<size={arg}><i>{text}</i></size>\n{text3}";
			narration.text = text4;
		}
	}

	private static string ResolveState()
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if ((object)MassageStateManager.Instance != null)
		{
			MassageState massageState = massageStateManager.State;
			BodyPoseController bodyPoseController = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
			if (bodyPoseController != null)
			{
				if ((object)bodyPoseController == null)
				{
					goto IL_026f;
				}
				if (bodyPoseController.IsAnnoyed)
				{
					goto IL_0269;
				}
			}
			if (massageStateManager.State != null)
			{
				if (!massageState.lastActionRejected && (massageState.rageCount <= 0 || !(30f > massageState.relaxation)))
				{
					if (PartCondition.Instance != null)
					{
						PartCondition partCondition = PartCondition.Instance;
						if ((object)PartCondition.Instance == null || partCondition.painUntil == null)
						{
							goto IL_026f;
						}
						int count = partCondition.painUntil.Count;
						if (count > 0)
						{
							return "flinch";
						}
					}
					if (bodyPoseController != null)
					{
						if ((object)bodyPoseController == null)
						{
							goto IL_026f;
						}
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
					bool flag = !(massageState.relaxation < 70f);
					string result = "relaxed";
					if (!flag)
					{
						result = "dry";
					}
					return result;
				}
				goto IL_0269;
			}
		}
		goto IL_026f;
		IL_0269:
		return "angry";
		IL_026f:
		throw new NullReferenceException();
	}
}
