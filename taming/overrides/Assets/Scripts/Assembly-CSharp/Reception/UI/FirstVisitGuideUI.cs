using Cpp2ILInjected;
using Reception.Controllers;
using UnityEngine;

namespace Reception.UI
{
	public class FirstVisitGuideUI : MonoBehaviour
	{
		[Header("Setup")]
		[Tooltip("Guide panel root (full-screen blocker) - the component disables it in Awake, so it's fine to leave it on while editing the scene")]
		public GameObject panelRoot;

		[Header("Debug")]
		[Tooltip("Check to force-show regardless of save data - for standalone testing without DataManager")]
		public bool debugForceShow;

		private int clickCount;

		public static FirstVisitGuideUI Instance { get; private set; }

		public bool IsShowing { get; private set; }

		private void Awake()
		{
			Instance = this;
			if (panelRoot != null)
			{
				panelRoot.SetActive(value: false);
			}
		}

		private void Start()
		{
			PlayerData playerData;
			if (!(DataManager.instance != null))
			{
				playerData = null;
			}
			else
			{
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				bool flag = instance.nowPlayer == null;
				playerData = instance.nowPlayer;
				if (!flag)
				{
					bool flag2 = !nowPlayer.receptionIntroSeen;
					playerData = instance.nowPlayer;
					if (flag2)
					{
						goto IL_00d6;
					}
					playerData = instance.nowPlayer;
				}
			}
			if (debugForceShow)
			{
				if (playerData != null)
				{
					goto IL_00d6;
				}
				goto IL_011d;
			}
			return;
			IL_011d:
			IsShowing = true;
			clickCount = 0;
			if (panelRoot != null)
			{
				panelRoot.SetActive(value: true);
			}
			if ((object)PlayerActionSequencer.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
			}
			return;
			IL_00d6:
			if (!playerData.receptionIntroSeen)
			{
				playerData.receptionIntroSeen = true;
				DataManager.instance.AutoSave();
			}
			goto IL_011d;
		}

		private void Update()
		{
			if (IsShowing && Input.GetMouseButtonDown(0) && ++clickCount >= 2)
			{
				IsShowing = false;
				if (panelRoot != null)
				{
					panelRoot.SetActive(value: false);
				}
				if ((object)PlayerActionSequencer.Instance != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
				}
			}
		}

		private void Close()
		{
			IsShowing = false;
			if (panelRoot != null)
			{
				panelRoot.SetActive(value: false);
			}
			if ((object)PlayerActionSequencer.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180482B60");
			}
		}

		private void OnDestroy()
		{
			if (Instance == this)
			{
				Instance = null;
			}
		}
	}
}
