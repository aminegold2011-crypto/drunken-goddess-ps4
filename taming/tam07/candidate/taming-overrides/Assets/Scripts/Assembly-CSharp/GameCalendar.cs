public static class GameCalendar
{
	private static readonly int[] DaysInMonth = new int[12]
	{
		31, 28, 31, 30, 31, 30, 31, 31, 30, 31,
		30, 31
	};

	public static int GetDaysInMonth(int month)
	{
		return DaysInMonth[month - 1];
	}

	public static int GetWeekdayIndex(int year, int month, int day)
	{
		int num = year * 365 + (day - 366);
		for (int i = 1; i < month; i++)
		{
			num += DaysInMonth[i - 1];
		}
		return num % 7;
	}
}
