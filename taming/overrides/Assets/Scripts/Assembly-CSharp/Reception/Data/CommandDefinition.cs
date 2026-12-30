using Cpp2ILInjected;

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
			//IL_003d: Expected VT, but got Obj
			this.id = id;
			this.labelKey = labelKey;
			int num = default;
			this.costSeconds = num;
			this.category = category;
			object obj = default;
			this.reaction = (ReactionThreshold)obj;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v26 @ stack_30+8]");
			_ = 0;
			bool flag = default;
			this.isLewd = flag;
		}
	}
}
