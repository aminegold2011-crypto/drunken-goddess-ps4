namespace Reception.Data
{
	public class GuestSlotState
	{
		public int slotIndex;

		public GuestGender gender;

		public GuestStep step;

		public string step1Face;

		public string step2Variant;

		public string step3Variant;

		public bool IsOccupied
		{
			get
			{
				bool flag = gender < GuestGender.None;
				bool flag2 = gender == GuestGender.None;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
		}
	}
}
