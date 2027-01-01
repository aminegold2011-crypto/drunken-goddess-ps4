using System;
using System.Collections.Generic;

namespace WRMY.Lobby
{
	[Serializable]
	public class ChatStageSettings
	{
		public List<ChatStageCast> chat;

		// Reconstructed from recovered Assembly-CSharp.dll IL (ChatStageSettings::.ctor).
		// The trailing decompiler note (unresolved call @1803F2F90) marks the elided base Object..ctor call.
		public ChatStageSettings()
		{
			chat = new List<ChatStageCast>();
		}
	}
}
