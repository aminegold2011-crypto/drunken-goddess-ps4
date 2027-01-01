using System.Collections;
using UnityEngine;

public class ArinIdleTalk : MonoBehaviour
{
	[Tooltip("Seconds without confirming a combo before Arin speaks (repeats while idle). Clicks and picking actions don't count")]
	[SerializeField]
	private float idleSeconds = 20f;

	private float idleTime;

	private int nagCount;

	private bool talking;

	private void Update()
	{
		if (ActionOrderManager.Instance != null && ActionOrderManager.Instance.IsConfirming)
		{
			nagCount = 0;
		}
		if (!talking && CanTalk())
		{
			idleTime += Time.deltaTime;
			if (idleTime >= idleSeconds)
			{
				idleTime = 0f;
				StartCoroutine(TalkRoutine(nagCount, true));
			}
		}
		else
		{
			idleTime = 0f;
		}
	}

	private IEnumerator TalkRoutine()
	{
		return TalkRoutine(nagCount, true);
	}

	private IEnumerator TalkRoutine(int stage, bool countNag)
	{
		talking = true;
		string prefix;
		switch (stage)
		{
		case 0:
			prefix = "idle_1st";
			break;
		case 1:
			prefix = "idle_2nd";
			break;
		case 2:
			prefix = "idle_3rd";
			break;
		default:
			prefix = "idle_4th";
			break;
		}
		if (countNag)
		{
			nagCount++;
		}
		RageReaction rage = RageReaction.Instance;
		string line = ArinRequest.RandomLine(prefix);
		if (rage != null && !string.IsNullOrEmpty(line))
		{
			rage.ShowArinText(line);
			yield return rage.WaitLine();
			if (rage != null && !rage.IsPlaying)
			{
				rage.ClearLines();
			}
		}
		talking = false;
	}

	private static bool CanTalk()
	{
		if (MassageStateManager.Instance == null)
		{
			return false;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if (massageStateManager.State == null || massageStateManager.State.IsSessionOver || massageStateManager.State.relaxation >= 100f)
		{
			return false;
		}
		if (ActionOrderManager.Instance == null || ActionOrderManager.Instance.IsConfirming)
		{
			return false;
		}
		if (SRouteMassage.IsOn)
		{
			return false;
		}
		if (SMMassage.Instance != null && SMMassage.Instance.IsActive)
		{
			return false;
		}
		if (RageReaction.Instance == null || RageReaction.Instance.IsPlaying || RageReaction.Instance.IsUILocked)
		{
			return false;
		}
		if (SleepCutController.Instance != null && SleepCutController.Instance.IsOpen)
		{
			return false;
		}
		if (ArinRequest.Instance != null && ArinRequest.Instance.IsBusy)
		{
			return false;
		}
		if (MassageTutorial.IsRunning)
		{
			return false;
		}
		UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
		if (uIManager == null)
		{
			return true;
		}
		return !uIManager.IsChangingPose;
	}
}
