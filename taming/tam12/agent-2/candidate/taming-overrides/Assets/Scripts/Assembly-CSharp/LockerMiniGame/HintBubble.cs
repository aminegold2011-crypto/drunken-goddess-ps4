using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace LockerMiniGame
{
	[RequireComponent(typeof(CanvasGroup))]
	public class HintBubble : MonoBehaviour
	{
		public enum Condition
		{
			SeenKey = 0,
			LockerFound = 1
		}

		public Condition condition;

		[Tooltip("seenTutorials key written when the target is clicked (SeenKey)")]
		public string seenKey = "hint.lobby.hall_door";

		[Tooltip("Clicking this marks the hint as seen (SeenKey)")]
		public Button target;

		[Tooltip("The hint only shows while this object is visible (e.g. the door)")]
		public GameObject requireActive;

		[Tooltip("DialogueManager's blocker: active while a dialogue runs")]
		public GameObject dialogueBlocker;

		[Header("Look")]
		public RectTransform mark;

		public float swingAngle = 8f;

		public float swingPeriod = 0.9f;

		public float fadeTime = 0.15f;

		private CanvasGroup _group;

		private static PlayerData Player
		{
			get
			{
				if (!(DataManager.instance != null))
				{
					return null;
				}
				return DataManager.instance.nowPlayer;
			}
		}

		private bool Done
		{
			get
			{
				PlayerData player = Player;
				if (player == null)
				{
					return true;
				}
				if (condition != Condition.LockerFound)
				{
					if (player.seenTutorials == null)
					{
						return false;
					}
					return player.seenTutorials.Contains(seenKey);
				}
				return player.lockerFoundDay >= 0;
			}
		}

		private void Awake()
		{
			_group = GetComponent<CanvasGroup>();
			_group.alpha = 0f;
			_group.blocksRaycasts = false;
			_group.interactable = false;
			if (target != null && condition == Condition.SeenKey)
			{
				target.onClick.AddListener(MarkSeen);
			}
		}

		private void OnDestroy()
		{
			if (target != null)
			{
				target.onClick.RemoveListener(MarkSeen);
			}
		}

		private void MarkSeen()
		{
			PlayerData player = Player;
			if (player != null && player.seenTutorials != null && !player.seenTutorials.Contains(seenKey))
			{
				player.seenTutorials.Add(seenKey);
				DataManager.instance.AutoSave();
			}
		}

		private void Update()
		{
			float targetAlpha = 0f;
			if (Player != null && !Done)
			{
				bool visible = true;
				if (requireActive != null && !requireActive.activeInHierarchy)
				{
					visible = false;
				}
				if (dialogueBlocker != null && dialogueBlocker.activeInHierarchy)
				{
					visible = false;
				}
				if (visible)
				{
					targetAlpha = 1f;
				}
			}
			float alpha = _group.alpha;
			float dt = Time.unscaledDeltaTime;
			float fade = Mathf.Max(0.01f, fadeTime);
			float diff = targetAlpha - alpha;
			float step = dt / fade;
			if (step >= Mathf.Abs(diff))
			{
				_group.alpha = targetAlpha;
			}
			else
			{
				float sign = ((diff >= 0f) ? 1f : (-1f));
				_group.alpha = alpha + sign * step;
			}
			if (mark != null && _group.alpha > 0f)
			{
				float phase = Time.unscaledTime * Mathf.PI * 2f / Mathf.Max(0.05f, swingPeriod);
				float z = swingAngle * Mathf.Sin(phase);
				mark.localRotation = Quaternion.Euler(0f, 0f, z);
			}
		}
	}
}
