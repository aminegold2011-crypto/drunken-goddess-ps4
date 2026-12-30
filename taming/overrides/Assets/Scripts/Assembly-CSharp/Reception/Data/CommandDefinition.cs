namespace Reception.Data
{
	public class CommandDefinition
	{
		public string id;

		public string labelKey;

		public CommandCategory category;

		public int costSeconds;

		public ReactionThreshold reaction;

		public bool isLewd;

		public int arousalDelta;

		public int orgasmDelta;

		public int suspicionDelta;

		public int expDelta;

		public int cumshotDelta;

		public int workProgressDelta;

		public bool isContinuous;

		public TouchCategory? touchCategory;

		public CommandDefinition(string id, string labelKey, CommandCategory category, int costSeconds, ReactionThreshold reaction, bool isLewd = true)
		{
			this.id = id;
			this.labelKey = labelKey;
			this.costSeconds = costSeconds;
			this.category = category;
			this.reaction = reaction;
			this.isLewd = isLewd;
		}
	}
}
