using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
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
		public string seenKey;

		[Tooltip("Clicking this marks the hint as seen (SeenKey)")]
		public Button target;

		[Tooltip("The hint only shows while this object is visible (e.g. the door)")]
		public GameObject requireActive;

		[Tooltip("DialogueManager's blocker: active while a dialogue runs")]
		public GameObject dialogueBlocker;

		[Header("Look")]
		public RectTransform mark;

		public float swingAngle;

		public float swingPeriod;

		public float fadeTime;

		private CanvasGroup _group;

		private static PlayerData Player
		{
			get
			{
				if (!(DataManager.instance != null))
				{
					return null;
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					return instance.nowPlayer;
				}
				return (PlayerData)(object)new NullReferenceException();
			}
		}

		private bool Done
		{
			get
			{
				PlayerData player = Player;
				if (player != null)
				{
					if (condition != Condition.LockerFound)
					{
						if (player.seenTutorials == null)
						{
							return false;
						}
						return ((List<object>)(object)player.seenTutorials).Contains((object)seenKey);
					}
					int num = player.lockerFoundDay >> 31;
					return (byte)(num ^ 1) != 0;
				}
				return true;
			}
		}

		private void Awake()
		{
			CanvasGroup component = GetComponent<CanvasGroup>();
			_group = component;
			_group.alpha = 0f;
			_group.blocksRaycasts = false;
			_group.interactable = false;
			if (target != null && condition == Condition.SeenKey)
			{
				Button button = target;
				UnityAction call = MarkSeen;
				button.onClick.AddListener(call);
			}
		}

		private void OnDestroy()
		{
			if (target != null)
			{
				Button button = target;
				UnityAction call = MarkSeen;
				button.onClick.RemoveListener(call);
			}
		}

		private void MarkSeen()
		{
			PlayerData player = Player;
			if (player != null && player.seenTutorials != null && !((List<object>)(object)player.seenTutorials).Contains((object)seenKey))
			{
				player.seenTutorials.Add(seenKey);
				DataManager.instance.AutoSave();
			}
		}

		private unsafe void Update()
		{
			//IL_0149: Expected F4, but got I4
			//IL_030d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0312: Expected Obj, but got Unknown
			//IL_031a: Invalid comparison between F4 and Obj
			//IL_0385: Expected VT, but got Ref
			//IL_02b4: Expected VT, but got Ref
			PlayerData player = Player;
			if (player != null)
			{
				int num;
				if (condition != Condition.LockerFound)
				{
					if (player.seenTutorials == null)
					{
						goto IL_0096;
					}
					bool flag = ((List<object>)(object)player.seenTutorials).Contains((object)seenKey);
					num = (flag ? 1 : 0);
				}
				else
				{
					int num2 = player.lockerFoundDay >> 31;
					num = num2 ^ 1;
				}
				if (num == 0)
				{
					goto IL_0096;
				}
			}
			goto IL_0140;
			IL_014e:
			float alpha = _group.alpha;
			float unscaledDeltaTime = Time.unscaledDeltaTime;
			bool flag2 = !(0.01f < fadeTime);
			float num3 = 0.01f;
			if (!flag2)
			{
				num3 = fadeTime;
			}
			float num5;
			float num4 = num5 - alpha;
			float num6 = unscaledDeltaTime / num3;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj = num4 & 0;
			float alpha2;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num6) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
			{
				float num7 = num5 - alpha;
				bool flag3 = !(num7 < 0f);
				float num8 = 1f;
				if (!flag3)
				{
					num8 = -1f;
				}
				float num9 = num8 * num6;
				alpha2 = num9 + alpha;
			}
			else
			{
				alpha2 = num5;
			}
			_group.alpha = alpha2;
			if (!(mark != null))
			{
				return;
			}
			float alpha3 = _group.alpha;
			if (alpha3 > 0f)
			{
				float unscaledTime = Time.unscaledTime;
				float num10 = unscaledTime * (float)Math.PI;
				bool flag4 = !(0.05f < swingPeriod);
				float num11 = 0.05f;
				if (!flag4)
				{
					num11 = swingPeriod;
				}
				float num12 = num10 + num10;
				float num13 = num12 / num11;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
				object obj2 = default;
				Quaternion quaternion = Quaternion.Euler((Vector3)(&obj2));
				mark.localRotation = (Quaternion)(&obj2);
			}
			return;
			IL_0140:
			num5 = 0f;
			goto IL_014e;
			IL_0096:
			if (requireActive != null && !requireActive.activeInHierarchy)
			{
				goto IL_0140;
			}
			if (dialogueBlocker != null)
			{
				bool flag5 = (object)dialogueBlocker == null;
				bool activeInHierarchy = dialogueBlocker.activeInHierarchy;
				if (flag5)
				{
					goto IL_0140;
				}
			}
			num5 = 1f;
			goto IL_014e;
		}

		public HintBubble()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C6B]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			seenKey = "hint.lobby.hall_door";
			swingAngle = 8f;
			swingPeriod = 0.9f;
			fadeTime = 0.15f;
		}
	}
}
