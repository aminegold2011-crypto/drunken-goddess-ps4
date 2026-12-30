namespace WRMY.Lobby
{
	public class ChatState
	{
	}

	public class XwitterPost
	{
	}

	public class MassagePartProgress
	{
	}

	public class PartNeglect
	{
	}

	public class ArinTolerance
	{
	}

	public static class XwitterFeed
	{
		public static void OnNewDay(PlayerData player)
		{
		}

		public static void OnVisitScheduled(PlayerData player, int daysLater)
		{
		}
	}

	public static class HStatus
	{
		public static void OnNewDay(PlayerData player)
		{
		}
	}
}

public static class UIText
{
	public static bool Has(string key)
	{
		return false;
	}

	public static string Get(string key)
	{
		return key;
	}

	public static string Get(string key, int language)
	{
		return key;
	}
}

public class FadeInOut
{
	public void FadeOutAndLoadScene(string sceneName)
	{
	}
}

public class SaveLoadPanel : UnityEngine.MonoBehaviour
{
	public enum Mode
	{
		Load = 0,
		Save = 1
	}

	public void Open(Mode mode)
	{
	}
}
