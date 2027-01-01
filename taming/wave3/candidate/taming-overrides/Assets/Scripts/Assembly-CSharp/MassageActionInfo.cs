public class MassageActionInfo
{
	public string pose;

	public string part;

	public string key;

	public int level;

	public int number;

	public const string SelfPart = "self";

	public float ejaculation;

	public float m;

	public float unlockM;

	public bool IsSelf
	{
		get
		{
			return part == "self";
		}
	}

	public bool DemoLocked
	{
		get
		{
			if (DataManager.IsDemo && (part == "self" || level >= 7))
			{
				return number > 1;
			}
			return false;
		}
	}
}
