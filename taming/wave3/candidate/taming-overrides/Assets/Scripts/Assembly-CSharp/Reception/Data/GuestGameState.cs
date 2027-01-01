namespace Reception.Data
{
	public class GuestGameState
	{
		public int slotIndex;

		public GuestGender gender;

		public bool isOccupied;

		public float suspicion;

		public bool isExposed;

		public GuestFace1State face1State;

		public int turnsUntilFaceCheck;

		public GuestRoute1Status route1Status;

		public bool route1Used;

		public bool isRoute2Active;

		public float route1TriggerTime = -1f;

		public int step3TurnsRemaining;

		public int route1StepCounter;

		public int blowjobCount;

		public int guestCumshotGauge;

		public int paradeRestTurns;

		public GuestActionState actionState;

		public int actionTurnsRemaining;

		public bool pendingReturnAfterMyDick;

		public bool myDickVisitDone;

		public Route1Outcome route1Outcome;

		public int meltdownStep3Turns;

		public void SetRoute1Outcome(Route1Outcome outcome)
		{
			if (route1Outcome == Route1Outcome.Pending)
			{
				route1Outcome = outcome;
			}
		}
	}
}
