using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Reception.Utils
{
	public class BlinkLoop
	{
		private MonoBehaviour host;

		private Coroutine running;

		public string NormalName { get; set; }

		public bool IsRunning => running != null;

		public HashSet<string> SuppressOn { get; }

		public BlinkLoop(MonoBehaviour host)
		{
			SuppressOn = new HashSet<string>();
			this.host = host;
		}

		public void Start(SingleSlot slot, string normalName, string blinkName, float minInterval = 3f, float maxInterval = 5f, float blinkDuration = 0.12f)
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
			NormalName = normalName;
			running = host.StartCoroutine(Loop(slot, blinkName, minInterval, maxInterval, blinkDuration));
		}

		public void Stop()
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
		}

		public void StopAndRestoreNormal(SingleSlot slot)
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
			if (slot != null && !string.IsNullOrEmpty(NormalName))
			{
				slot.Set(NormalName);
			}
		}

		private IEnumerator Loop(SingleSlot slot, string blinkName, float minInterval, float maxInterval, float blinkDuration)
		{
			if (slot != null)
			{
				slot.Set(NormalName);
			}
			while (true)
			{
				yield return new WaitForSeconds(Random.Range(minInterval, maxInterval));
				if (!IsSuppressed(NormalName) && slot != null)
				{
					slot.Set(blinkName);
					yield return new WaitForSeconds(blinkDuration);
					slot.Set(NormalName);
				}
			}
		}

		private bool IsSuppressed(string normalName)
		{
			if (string.IsNullOrEmpty(normalName))
			{
				return false;
			}
			foreach (string item in SuppressOn)
			{
				if (normalName == item)
				{
					return true;
				}
				if (normalName.Length <= item.Length + 1)
				{
					continue;
				}
				if (!normalName.StartsWith(item))
				{
					continue;
				}
				if (normalName[item.Length] != '_')
				{
					continue;
				}
				int index = item.Length + 1;
				bool allDigits = true;
				while (index < normalName.Length)
				{
					char c = normalName[index];
					if (c < '0' || c > '9')
					{
						allDigits = false;
						break;
					}
					index++;
				}
				if (allDigits)
				{
					return true;
				}
			}
			return false;
		}
	}
}
