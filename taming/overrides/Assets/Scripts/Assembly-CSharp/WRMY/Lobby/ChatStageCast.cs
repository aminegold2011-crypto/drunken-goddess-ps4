using System;
using Cpp2ILInjected;
using UnityEngine;

namespace WRMY.Lobby
{
	[Serializable]
	public class ChatStageCast
	{
		public string cast;

		public Vector2 offset;

		public float scale;

		public Vector2 boxOffset;

		public ChatStageCast()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6D6D]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			cast = "";
			scale = 1f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}
	}
}
