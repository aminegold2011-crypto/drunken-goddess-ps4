using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;

[RequireComponent(typeof(CanvasGroup))]
public class TutorialPopup : MonoBehaviour, IPointerClickHandler, IEventSystemHandler
{
	[Tooltip("Unique key recorded in the save. Must not overlap with other tutorial popups")]
	[SerializeField]
	private string tutorialKey;

	private CanvasGroup canvasGroup;

	private void Awake()
	{
		CanvasGroup component = GetComponent<CanvasGroup>();
		canvasGroup = component;
		canvasGroup.alpha = 0f;
		canvasGroup.blocksRaycasts = false;
		canvasGroup.interactable = false;
	}

	public bool HasBeenSeen()
	{
		DataManager instance = DataManager.instance;
		if (DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null && nowPlayer.seenTutorials != null)
			{
				return nowPlayer.seenTutorials.Contains(tutorialKey);
			}
		}
		return false;
	}

	public void ShowIfNotSeen()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (!nowPlayer.seenTutorials.Contains(tutorialKey))
		{
			canvasGroup.alpha = 1f;
			canvasGroup.blocksRaycasts = true;
			canvasGroup.interactable = true;
		}
	}

	public void Show()
	{
		canvasGroup.alpha = 1f;
		canvasGroup.blocksRaycasts = true;
		canvasGroup.interactable = true;
	}

	public void OnPointerClick(PointerEventData eventData)
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		List<string> seenTutorials = nowPlayer.seenTutorials;
		if (!nowPlayer.seenTutorials.Contains(tutorialKey))
		{
			seenTutorials.Add(tutorialKey);
			DataManager.instance.AutoSave();
		}
		canvasGroup.alpha = 0f;
		canvasGroup.blocksRaycasts = false;
		canvasGroup.interactable = false;
	}

	private void MarkSeen()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		List<string> seenTutorials = nowPlayer.seenTutorials;
		if (!nowPlayer.seenTutorials.Contains(tutorialKey))
		{
			seenTutorials.Add(tutorialKey);
			DataManager.instance.AutoSave();
		}
	}

	private void Hide()
	{
		canvasGroup.alpha = 0f;
		canvasGroup.blocksRaycasts = false;
		canvasGroup.interactable = false;
	}
}
