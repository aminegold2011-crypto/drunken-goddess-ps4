using System;
using System.Collections;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using UnityEngine;

namespace Reception.Utils
{
	public class BlinkLoop
	{
		private MonoBehaviour host;

		private Coroutine running;

		public string NormalName { get; set; }

		public bool IsRunning
		{
			get
			{
				return running != null;
			}
		}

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
			while (true)
			{
				slot.Set(NormalName);
				yield return new WaitForSeconds(UnityEngine.Random.Range(minInterval, maxInterval));
				if (!IsSuppressed(NormalName))
				{
					slot.Set(blinkName);
					yield return new WaitForSeconds(blinkDuration);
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
				if (normalName.Length > item.Length + 1 && normalName.StartsWith(item) && normalName[item.Length] == '_')
				{
					int num = item.Length + 1;
					bool allDigits = true;
					while (num < normalName.Length)
					{
						char c = normalName[num];
						if (c < '0' || c > '9')
						{
							allDigits = false;
							break;
						}
						num++;
					}
					if (allDigits)
					{
						return true;
					}
				}
			}
			return false;
		}
	}
}
