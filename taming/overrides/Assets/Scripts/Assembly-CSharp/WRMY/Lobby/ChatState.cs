using System;

namespace WRMY.Lobby
{
	[Serializable]
	public class ChatState
	{
		public string who;

		public int day = -1;

		public int shopState;

		public int count;

		public string lastFile = "";

		public int eventDay = -1;
	}
}
