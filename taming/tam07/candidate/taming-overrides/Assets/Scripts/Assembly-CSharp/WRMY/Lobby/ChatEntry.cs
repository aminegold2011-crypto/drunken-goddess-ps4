using System;

namespace WRMY.Lobby
{
	public class ChatEntry
	{
		public readonly string Who;

		public readonly string File;

		public Func<PlayerData, bool> When;

		public int Slots = 7;

		public int MinCount = 1;

		public int MaxCount = 2147483647;

		public int Priority;

		public float Weight = 1f;

		public bool Once;

		public bool Event;

		public bool ShowCharacter = true;

		public ChatEntry(string who, string file)
		{
			Who = who;
			File = file;
		}
	}
}
