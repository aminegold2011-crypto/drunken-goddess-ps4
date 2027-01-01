using UnityEngine;

[DefaultExecutionOrder(-50)]
public class DateSkipDebug : MonoBehaviour
{
	public enum Rank
	{
		S = 0,
		A = 1,
		B = 2,
		C = 3,
		F = 4,
		Rage = 5
	}

	[Tooltip("Turn off to play the DateSkip scene with the normal save data")]
	[SerializeField]
	private bool applyOnPlay = true;

	[Header("Massage day (start date)")]
	[SerializeField]
	private int year = 1;

	[Range(1f, 12f)]
	[SerializeField]
	private int month = 6;

	[Range(1f, 31f)]
	[SerializeField]
	private int day = 12;

	[Header("Result")]
	[SerializeField]
	private Rank rank = Rank.B;

	[Tooltip("Affection when the massage ended (Lv1 = 0-19, Lv2 = 20-39, Lv3 = 40-69, Lv4 = 70-99, Lv5 = 100)")]
	[Range(0f, 100f)]
	[SerializeField]
	private float affection = 10f;

	[Tooltip("Days until the next visit. 0 = random in the same range as the massage ending (S 3 / A 6-8 / B 13-15 / C 29-31 / F 80-100)")]
	[SerializeField]
	private int visitDays;

	private void OnDestroy()
	{
		DataManager.SuppressAutoSave = false;
	}

	private void Start()
	{
	}

	private int RandomDays()
	{
		switch (rank)
		{
		case Rank.S:
			return 3;
		case Rank.A:
			return Random.Range(6, 9);
		case Rank.B:
			return Random.Range(13, 16);
		case Rank.C:
			return Random.Range(29, 32);
		default:
			return Random.Range(80, 101);
		}
	}
}
