using UnityEngine;

// Reconstructed from recovered Assembly-CSharp.dll IL (RVA 0x7444c..0x7489c).
// Awake's MassageState field-initializer block is the IL2CPP-inlined body of
// MassageState..ctor (the trailing _002Ector call); source level is simply
// State = new MassageState(); followed by the inlined ApplyLateStart() logic.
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
			State.lateForMassage = true;
			float num = State.totalTime - 5f;
			State.time = (num > 0f) ? num : 0f;
			State.otherMinutes += 5f;
			State.rageCount = 1;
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
