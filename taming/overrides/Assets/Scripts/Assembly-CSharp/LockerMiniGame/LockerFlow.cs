namespace LockerMiniGame
{
	public static class LockerFlow
	{
		public static LockerReturn Pending;

		public static bool IsAloneDay(int calendarDay)
		{
			return calendarDay % 4 == 1;
		}
	}
}
