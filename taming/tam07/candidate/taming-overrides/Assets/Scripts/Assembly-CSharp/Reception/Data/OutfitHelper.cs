namespace Reception.Data
{
	public static class OutfitHelper
	{
		public static (int, int) ToIndices(OutfitState s)
		{
			switch (s)
			{
			case OutfitState.Top1Bot2:
				return (1, 2);
			case OutfitState.Top1Bot1:
				return (1, 1);
			case OutfitState.Top1Bot0:
				return (1, 0);
			case OutfitState.Top0Bot2:
				return (0, 2);
			case OutfitState.Top0Bot1:
				return (0, 1);
			case OutfitState.Top0Bot0:
				return (0, 0);
			default:
				return (-1, -1);
			}
		}

		public static OutfitState FromIndices(int top, int bottom)
		{
			if (top == -1 || bottom == -1)
			{
				return OutfitState.Off;
			}
			if (top == 1)
			{
				if (bottom != 2)
				{
					if (bottom == top)
					{
						return OutfitState.Top1Bot1;
					}
					if (bottom == 0)
					{
						return OutfitState.Top1Bot0;
					}
				}
			}
			else if (top == 0)
			{
				if (bottom == 2)
				{
					return OutfitState.Top0Bot2;
				}
				if (bottom == 1)
				{
					return OutfitState.Top0Bot1;
				}
				if (bottom == 0)
				{
					return OutfitState.Top0Bot0;
				}
				return (OutfitState)top;
			}
			return OutfitState.Top1Bot2;
		}

		public static bool IsTopExposed(OutfitState s)
		{
			(int top, int _) = ToIndices(s);
			return top == 0 || top == -1;
		}

		public static bool IsBotSlightlyExposed(OutfitState s)
		{
			(int _, int bottom) = ToIndices(s);
			return bottom == 1;
		}

		public static bool IsBotFullyExposed(OutfitState s)
		{
			(int _, int bottom) = ToIndices(s);
			return bottom == 0 || bottom == -1;
		}

		public static bool IsBotExposed(OutfitState s)
		{
			(int _, int bottom) = ToIndices(s);
			return bottom == 1 || bottom == 0 || bottom == -1;
		}
	}
}
