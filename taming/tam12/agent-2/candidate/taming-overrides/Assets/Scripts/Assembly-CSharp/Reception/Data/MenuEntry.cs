namespace Reception.Data
{
	public class MenuEntry
	{
		public string id;

		public string labelKey;

		public int costSeconds;

		public MenuEntry(string id, string labelKey, int costSeconds)
		{
			this.id = id;
			this.labelKey = labelKey;
			this.costSeconds = costSeconds;
		}
	}
}
