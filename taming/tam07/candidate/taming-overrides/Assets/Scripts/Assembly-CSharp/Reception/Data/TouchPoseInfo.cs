namespace Reception.Data
{
	public class TouchPoseInfo
	{
		public string playerPose;

		public int bodyIndex;

		public string armName;

		public string armNameAlt;

		public bool useVibration;

		public bool useAlternation;

		public float duration;

		public TouchPoseInfo(string pose, int bodyIdx, string arm, string armAlt = null, bool vibration = false, bool alternation = false, float duration = 4f)
		{
			playerPose = pose;
			bodyIndex = bodyIdx;
			armName = arm;
			string text = default;
			armNameAlt = text;
			bool flag = default;
			useVibration = flag;
			bool flag2 = default;
			useAlternation = flag2;
			float num = default;
			this.duration = num;
		}
	}
}
