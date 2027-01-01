using System;
using System.Collections.Generic;

namespace Reception.Data
{
	public static class WeltsCalculator
	{
		private const float WindowSeconds = 180f;

		public static void OnSpank(GameState state)
		{
			if (state == null)
			{
				return;
			}
			state.spankTimestamps.Add(state.totalTimeSeconds - state.timeLeftSeconds);
			UpdateWelts(state);
		}

		public static void UpdateWelts(GameState state)
		{
			if (state == null)
			{
				return;
			}
			float now = state.totalTimeSeconds - state.timeLeftSeconds;
			state.spankTimestamps.RemoveAll((float t) =>
			{
				float age = now - t;
				return !(age < WindowSeconds) && age != WindowSeconds;
			});
			int count = state.spankTimestamps.Count;
			bool level1;
			bool level2;
			if (count >= 10)
			{
				level1 = true;
				level2 = true;
			}
			else if (count >= 7)
			{
				level1 = false;
				level2 = true;
			}
			else if (count >= 3)
			{
				level1 = true;
				level2 = false;
			}
			else
			{
				level1 = false;
				level2 = false;
			}
			state.weltsLevel1 = level1;
			state.weltsLevel2 = level2;
		}
	}
}
