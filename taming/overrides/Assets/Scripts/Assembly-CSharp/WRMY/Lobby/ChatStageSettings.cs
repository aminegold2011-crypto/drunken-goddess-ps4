using System;
using System.Collections.Generic;

namespace WRMY.Lobby
{
	[Serializable]
	public class ChatStageSettings
	{
		public List<ChatStageCast> chat = new List<ChatStageCast>();
	}
}
