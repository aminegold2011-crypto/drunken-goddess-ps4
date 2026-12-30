namespace Reception.UI
{
	public struct ChoiceItem
	{
		public string label;

		public bool enabled;

		public ChoiceItem(string label, bool enabled = true)
		{
			this.label = label;
			this.enabled = enabled;
		}
	}
}
