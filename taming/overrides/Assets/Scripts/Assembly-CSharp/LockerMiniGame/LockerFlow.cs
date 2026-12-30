namespace LockerMiniGame
{
	public static class LockerFlow
	{
		public static LockerReturn Pending;

		public static bool IsAloneDay(int calendarDay)
		{
			// IL RVA 0x13a74c: calendarDay & 0x80000003 (signed modulo 4) with
			// negative-remainder fixup ((n - 1) | -4) + 1, then (n - 1) == 0.
			// Equivalent to calendarDay % 4 == 1.
			return calendarDay % 4 == 1;
		}
	}
}
