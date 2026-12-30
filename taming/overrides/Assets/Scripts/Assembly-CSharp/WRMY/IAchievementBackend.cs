namespace WRMY
{
	public interface IAchievementBackend
	{
		void Unlock(string apiName);

		void Clear(string apiName);
	}
}
