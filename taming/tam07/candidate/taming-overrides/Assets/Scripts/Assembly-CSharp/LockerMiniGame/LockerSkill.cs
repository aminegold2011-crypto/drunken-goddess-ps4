namespace LockerMiniGame
{
	public static class LockerSkill
	{
		public const int MaxLevel = 5;

		public const int Needed = 3;

		public static bool OfferPending;

		public static int Level(PlayerData p)
		{
			int result;
			if (p != null)
			{
				result = p.lockerSkillLevel;
				if (p.lockerSkillLevel >= 1)
				{
					if (p.lockerSkillLevel > 5)
					{
						return 5;
					}
					goto IL_0085;
				}
			}
			result = 1;
			goto IL_0085;
			IL_0085:
			return result;
		}

		public static int Count(PlayerData p)
		{
			int result;
			if (p != null)
			{
				result = p.lockerSkillCount;
				if (p.lockerSkillCount >= 0)
				{
					if (p.lockerSkillCount > 3)
					{
						return 3;
					}
					goto IL_0085;
				}
			}
			result = 0;
			goto IL_0085;
			IL_0085:
			return result;
		}

		public static bool CountsPlays(int level)
		{
			return level <= 1;
		}

		private static bool OfferDue(PlayerData p, LockerResult result)
		{
			if (p != null && (p.lockerSkillLevel < 1 || (p.lockerSkillLevel <= 5 && p.lockerSkillLevel == 1)) && !p.lockerSkillOfferSeen)
			{
				if (result == LockerResult.TimeOver)
				{
					return true;
				}
				return result == LockerResult.Quit;
			}
			return false;
		}

		public static bool CheckOffer(PlayerData p, LockerResult result)
		{
			if (p != null && (p.lockerSkillLevel < 1 || (p.lockerSkillLevel <= 5 && p.lockerSkillLevel == 1)) && !p.lockerSkillOfferSeen && (result == LockerResult.TimeOver || result == LockerResult.Quit))
			{
				OfferPending = true;
				return true;
			}
			return false;
		}

		public static void AcceptOffer(PlayerData p)
		{
			if (p != null && (p.lockerSkillLevel < 1 || (p.lockerSkillLevel <= 5 && p.lockerSkillLevel == 1)))
			{
				p.lockerSkillLevel = 2;
			}
		}

		public static int Record(PlayerData p, LockerResult result)
		{
			if (p == null)
			{
				return 0;
			}
			int num = p.lockerSkillLevel;
			bool flag2;
			if (p.lockerSkillLevel < 1)
			{
				p.lockerSkillLevel = 1;
				num = 1;
				if (result == LockerResult.Cleared)
				{
					flag2 = true;
				}
				else if (result == LockerResult.TimeOver)
				{
					flag2 = p.lockerSkillOfferSeen;
				}
				else
				{
					flag2 = false;
				}
			}
			else if (num > 5)
			{
				p.lockerSkillLevel = 5;
				return 0;
			}
			else
			{
				p.lockerSkillLevel = num;
				if (num >= 5)
				{
					return 0;
				}
				if (num <= 1)
				{
					if (result == LockerResult.Cleared)
					{
						flag2 = true;
					}
					else if (result == LockerResult.TimeOver)
					{
						flag2 = p.lockerSkillOfferSeen;
					}
					else
					{
						flag2 = false;
					}
				}
				else
				{
					flag2 = (result == LockerResult.Cleared);
				}
			}
			if (!flag2)
			{
				return 0;
			}
			int num2 = p.lockerSkillCount;
			if (num2 < 0)
			{
				num2 = 0;
			}
			p.lockerSkillCount = num2 + 1;
			if (p.lockerSkillCount >= 3)
			{
				p.lockerSkillCount = 0;
				p.lockerSkillLevel = num + 1;
				return num + 1;
			}
			return 0;
		}
	}
}
