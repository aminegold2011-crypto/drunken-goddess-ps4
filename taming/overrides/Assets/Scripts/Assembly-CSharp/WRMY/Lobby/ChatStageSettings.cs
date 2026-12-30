using System;
using System.Collections.Generic;
using Cpp2ILInjected;

namespace WRMY.Lobby
{
	[Serializable]
	public class ChatStageSettings
	{
		public List<ChatStageCast> chat;

		public ChatStageSettings()
		{
			List<ChatStageCast> list = new List<ChatStageCast>();
			chat = list;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}
	}
}
