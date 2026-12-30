using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class SMBarController : MonoBehaviour
{
	private const int ChoiceThreshold = 20;

	private const int MaxStat = 100;

	[Header("Bars (root needs a CanvasGroup)")]
	[SerializeField]
	private CanvasGroup smBarGroup;

	[SerializeField]
	private CanvasGroup sBarGroup;

	[SerializeField]
	private CanvasGroup mBarGroup;

	[Header("SM Bar gauges (0~20)")]
	[SerializeField]
	private Image smSFillImage;

	[SerializeField]
	private Image smMFillImage;

	[SerializeField]
	private TMP_Text smSText;

	[SerializeField]
	private TMP_Text smMText;

	[SerializeField]
	private SMChoiceIcon sIcon;

	[SerializeField]
	private SMChoiceIcon mIcon;

	[Header("S Bar / M Bar gauges (0~100, after choosing)")]
	[SerializeField]
	private Image sBarFillImage;

	[SerializeField]
	private TMP_Text sBarText;

	[SerializeField]
	private Image mBarFillImage;

	[SerializeField]
	private TMP_Text mBarText;

	[SerializeField]
	private float fadeDuration = 0.6f;

	[SerializeField]
	private float pauseBeforeFadeIn = 0.5f;

	[Header("Tutorial")]
	[SerializeField]
	private TutorialPopup choiceTutorial;

	[Header("Demo")]
	[Tooltip("Demo only: seconds after the bars and chapter text fade out before the chapter screen starts")]
	[SerializeField]
	private float demoShowcaseDelay = 1.2f;

	[Header("Chapter")]
	[SerializeField]
	private ChapterTitle chapterTitle;

	private void Start()
	{
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		CanvasGroup target;
		if (nowPlayer.smChoice == 1)
		{
			target = sBarGroup;
		}
		else if (nowPlayer.smChoice == 2)
		{
			target = mBarGroup;
		}
		else
		{
			target = smBarGroup;
		}
		ShowOnly(target);
		RefreshGauges();
	}

	private void ShowOnly(CanvasGroup target)
	{
		bool flag = target == smBarGroup;
		smBarGroup.alpha = flag ? 1f : 0f;
		smBarGroup.gameObject.SetActive(flag);
		smBarGroup.interactable = flag;
		smBarGroup.blocksRaycasts = flag;
		bool flag2 = target == sBarGroup;
		sBarGroup.alpha = flag2 ? 1f : 0f;
		sBarGroup.gameObject.SetActive(flag2);
		sBarGroup.interactable = flag2;
		sBarGroup.blocksRaycasts = flag2;
		bool flag3 = target == mBarGroup;
		mBarGroup.alpha = flag3 ? 1f : 0f;
		mBarGroup.gameObject.SetActive(flag3);
		mBarGroup.interactable = flag3;
		mBarGroup.blocksRaycasts = flag3;
	}

	private void SetGroup(CanvasGroup group, bool visible)
	{
		group.alpha = visible ? 1f : 0f;
		group.gameObject.SetActive(visible);
		group.interactable = visible;
		group.blocksRaycasts = visible;
	}

	public void RefreshGauges()
	{
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		float num = nowPlayer.s / 20f;
		if (0f > num)
		{
			num = 0f;
		}
		else if (num > 1f)
		{
			num = 1f;
		}
		smSFillImage.fillAmount = num;
		float num2 = nowPlayer.m / 20f;
		if (0f > num2)
		{
			num2 = 0f;
		}
		else if (num2 > 1f)
		{
			num2 = 1f;
		}
		smMFillImage.fillAmount = num2;
		smSText.text = $"{nowPlayer.s:0.#}/{ChoiceThreshold}";
		smMText.text = $"{nowPlayer.m:0.#}/{ChoiceThreshold}";
		sIcon.SetClickable(nowPlayer.smChoice == 0 && nowPlayer.s >= 20f);
		mIcon.SetClickable(nowPlayer.smChoice == 0 && nowPlayer.m >= 20f);
		if (nowPlayer.smChoice == 0 && choiceTutorial != null)
		{
			choiceTutorial.ShowIfNotSeen();
		}
		float num3 = nowPlayer.s / 100f;
		if (0f > num3)
		{
			num3 = 0f;
		}
		else if (num3 > 1f)
		{
			num3 = 1f;
		}
		sBarFillImage.fillAmount = num3;
		sBarText.text = $"{nowPlayer.s:0.#}/{MaxStat}";
		float num4 = nowPlayer.m / 100f;
		if (0f > num4)
		{
			num4 = 0f;
		}
		else if (num4 > 1f)
		{
			num4 = 1f;
		}
		mBarFillImage.fillAmount = num4;
		mBarText.text = $"{nowPlayer.m:0.#}/{MaxStat}";
	}

	public void SelectPath(bool isS)
	{
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		if (nowPlayer.smChoice != 0)
		{
			return;
		}
		nowPlayer.smChoice = isS ? 1 : 2;
		DataManager.instance.nowPlayer.currentChapter = 2;
		sIcon.SetClickable(false);
		mIcon.SetClickable(false);
		CanvasGroup chosen = isS ? sBarGroup : mBarGroup;
		chosen.gameObject.SetActive(true);
		chosen.alpha = 0f;
		RefreshGauges();
		Sequence sequence = DOTween.Sequence();
		sequence.Append(smBarGroup.DOFade(0f, fadeDuration));
		if (chapterTitle != null)
		{
			sequence.Join(chapterTitle.Group.DOFade(0f, fadeDuration));
		}
		sequence.AppendCallback(delegate
		{
			smBarGroup.alpha = 0f;
			smBarGroup.gameObject.SetActive(false);
			smBarGroup.interactable = false;
			smBarGroup.blocksRaycasts = false;
			if (chapterTitle != null)
			{
				chapterTitle.Refresh();
			}
		});
		if (DataManager.IsDemo && DemoShowcase.Instance != null)
		{
			sequence.AppendInterval(demoShowcaseDelay);
			sequence.AppendCallback(delegate
			{
				DemoShowcase.Instance.Play(isS, showChapter: true);
			});
		}
		else
		{
			sequence.AppendInterval(pauseBeforeFadeIn);
			sequence.Append(chosen.DOFade(1f, fadeDuration));
			if (chapterTitle != null)
			{
				sequence.Join(chapterTitle.Group.DOFade(1f, fadeDuration));
			}
			sequence.AppendCallback(delegate
			{
				chosen.interactable = true;
				chosen.blocksRaycasts = true;
			});
		}
	}
}
