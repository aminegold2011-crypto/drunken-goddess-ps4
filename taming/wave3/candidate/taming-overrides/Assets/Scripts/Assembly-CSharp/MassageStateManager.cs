using System.Collections.Generic;
using UnityEngine;

public class MassageStateManager : MonoBehaviour
{
	public static MassageStateManager Instance { get; private set; }

	public MassageState State { get; private set; }

	private void Awake()
	{
		Instance = this;
		State = new MassageState();
		ApplyLateStart();
	}

	private void ApplyLateStart()
	{
		if (!(DataManager.instance != null))
		{
			return;
		}
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (instance.nowPlayer != null && nowPlayer.arinMassageLate)
		{
			nowPlayer.arinMassageLate = false;
			MassageState massageState = State;
			massageState.lateForMassage = true;
			MassageState massageState2 = State;
			float num = massageState2.totalTime - 5f;
			bool flag = !(0f < num);
			float time = 0f;
			if (!flag)
			{
				time = num;
			}
			massageState2.time = time;
			MassageState massageState3 = State;
			float otherMinutes = massageState3.otherMinutes + 5f;
			massageState3.otherMinutes = otherMinutes;
			MassageState massageState4 = State;
			massageState4.rageCount = 1;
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
