using System;

namespace WRMY.Lobby
{
	[Serializable]
	public class ChatState
	{
		public string who;

		public int day;

		public int shopState;

		public int count;

		public string lastFile;

		public int eventDay;

		// Reconstructed from recovered Assembly-CSharp.dll IL (ChatState::.ctor RVA 0x14fe50).
		// who/shopState/count stay default-initialized; day=-1, lastFile="", eventDay=-1.
		public ChatState()
		{
			day = -1;
			lastFile = "";
			eventDay = -1;
		}
	}
}
