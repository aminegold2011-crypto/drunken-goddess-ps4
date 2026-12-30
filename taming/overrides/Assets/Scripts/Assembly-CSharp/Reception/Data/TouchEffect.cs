namespace Reception.Data
{
	public class TouchEffect
	{
		public int arousalSuccess;

		public int arousalRefuse;

		public int obedienceSuccess;

		public int obedienceRefuse;

		public int orgasmSuccess;

		public TouchEffect(int aS, int aR, int oS, int oR, int orgS)
		{
			int num = default;
			obedienceRefuse = num;
			arousalSuccess = aS;
			obedienceSuccess = oS;
			int num2 = default;
			orgasmSuccess = num2;
			arousalRefuse = aR;
		}
	}
}
