namespace Reception.Data
{
	public struct ExpressionTokens
	{
		public string head;

		public string eyebrow;

		public string eye;

		public string mouth;

		public string blush;

		public string despise;

		public ExpressionTokens(string head, string eyebrow, string eye, string mouth, string blush = null, string despise = null)
		{
			this.head = head;
			this.eyebrow = eyebrow;
			this.eye = eye;
			this.mouth = mouth;
			this.blush = blush;
			this.despise = despise;
		}

		public static ExpressionTokens HeadOnly(string head)
		{
			return new ExpressionTokens(head, null, null, null, null, null);
		}
	}
}
