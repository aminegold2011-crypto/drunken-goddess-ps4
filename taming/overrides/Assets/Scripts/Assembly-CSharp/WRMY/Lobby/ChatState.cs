using System;
using Cpp2ILInjected;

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

		public ChatState()
		{
			//IL_0058: Expected I4, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6D7F]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			day = -1;
			lastFile = "";
			eventDay = -1;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}
	}
}
