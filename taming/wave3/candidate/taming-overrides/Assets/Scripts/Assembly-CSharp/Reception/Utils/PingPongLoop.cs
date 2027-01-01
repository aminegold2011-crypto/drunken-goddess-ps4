using System.Collections;
using UnityEngine;

namespace Reception.Utils
{
	public class PingPongLoop
	{
		private MonoBehaviour host;

		private Coroutine running;

		public bool IsRunning => running != null;

		public PingPongLoop(MonoBehaviour host)
		{
			this.host = host;
		}

		public void Start(GameObject a, GameObject b, float interval)
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
			running = host.StartCoroutine(Loop(a, b, interval));
		}

		public void Stop()
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
		}

		private IEnumerator Loop(GameObject a, GameObject b, float interval)
		{
			bool aOn = true;
			while (true)
			{
				if (a != null)
				{
					a.SetActive(aOn);
				}
				if (b != null)
				{
					b.SetActive(!aOn);
				}
				yield return new WaitForSeconds(interval);
				aOn = !aOn;
			}
		}
	}
}
