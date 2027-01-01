using System;
using System.Collections.Generic;
using Reception.Data;

namespace Reception.Controllers
{
	public static class OutfitTransitionRules
	{
		public class Transition
		{
			public OutfitState target;

			public string commandLabelKey;

			public string commandIdSuffix;

			public Transition(OutfitState target, string labelKey, string idSuffix)
			{
				this.target = target;
				commandLabelKey = labelKey;
				commandIdSuffix = idSuffix;
			}
		}

		public static List<Transition> GetPossibleTransitions(DanaPose pose, OutfitState current)
		{
			List<Transition> list = new List<Transition>();
			if (current == OutfitState.Off)
			{
				list.Add(new Transition(OutfitState.Top0Bot0, "outfit.put_on", "put_on"));
				return list;
			}
			if (current == OutfitState.Top0Bot0)
			{
				list.Add(new Transition(OutfitState.Off, "outfit.full_off", "full_off"));
			}
			(int top, int bottom) tuple = OutfitHelper.ToIndices(current);
			int num = tuple.bottom;
			int top2 = tuple.top;
			if (tuple != (-1, -1))
			{
				bool flag = pose <= DanaPose.B || pose == DanaPose.C1;
				bool flag3 = pose == DanaPose.C1 || pose == DanaPose.B2;
				int maxBottom = (flag3 ? 1 : 2);
				if (num < maxBottom)
				{
					OutfitState target = OutfitHelper.FromIndices(top2, num + 1);
					list.Add(new Transition(target, "outfit.bot_put_on", "bot_put_on"));
				}
				if (num > 0)
				{
					OutfitState target2 = OutfitHelper.FromIndices(top2, num - 1);
					if (!flag3 && num != 1)
					{
						list.Add(new Transition(target2, "outfit.bot_off_slight", "bot_off_slight"));
					}
					else
					{
						list.Add(new Transition(target2, "outfit.bot_off_full", "bot_off_full"));
					}
				}
				if (flag)
				{
					if (top2 == 1)
					{
						OutfitState target3 = OutfitHelper.FromIndices(0, num);
						list.Add(new Transition(target3, "outfit.top_off", "top_off"));
					}
					else if (top2 == 0)
					{
						OutfitState target4 = OutfitHelper.FromIndices(1, num);
						list.Add(new Transition(target4, "outfit.top_put_on", "top_put_on"));
					}
				}
			}
			return list;
		}

		public static bool CanChangeBottom(DanaPose pose)
		{
			return true;
		}

		public static bool CanChangeTop(DanaPose pose)
		{
			return pose <= DanaPose.B || pose == DanaPose.C1;
		}
	}
}
