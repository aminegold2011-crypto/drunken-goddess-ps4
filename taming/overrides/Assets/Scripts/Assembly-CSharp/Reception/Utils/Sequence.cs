using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace Reception.Utils
{
	public class Sequence
	{
		private MonoBehaviour host;

		private List<Func<IEnumerator>> steps;

		private Coroutine running;

		public bool IsRunning => running != null;

		public bool IsFinished { get; private set; }

		public Sequence(MonoBehaviour host)
		{
			steps = new List<Func<IEnumerator>>();
			this.host = host;
		}

		public Sequence Wait(float seconds)
		{
			steps.Add(() => WaitStep(seconds));
			return this;
		}

		public Sequence WaitRandom(float min, float max)
		{
			steps.Add(() => WaitStep(UnityEngine.Random.Range(min, max)));
			return this;
		}

		public Sequence Do(Action action)
		{
			steps.Add(() => DoStep(action));
			return this;
		}

		public Sequence WaitUntil(Func<bool> condition)
		{
			steps.Add(() => WaitUntilStep(condition));
			return this;
		}

		public Sequence Yield(Func<IEnumerator> coroutineFactory)
		{
			steps.Add(coroutineFactory);
			return this;
		}

		public Sequence Start()
		{
			if (running == null)
			{
				IsFinished = false;
				running = host.StartCoroutine(Run());
				return this;
			}
			return this;
		}

		public void Stop()
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
		}

		private IEnumerator Run()
		{
			for (int i = 0; i < steps.Count; i++)
			{
				yield return host.StartCoroutine(steps[i]());
			}
			running = null;
			IsFinished = true;
		}

		private IEnumerator WaitStep(float seconds)
		{
			yield return new WaitForSeconds(seconds);
		}

		private IEnumerator DoStep(Action action)
		{
			action?.Invoke();
			yield break;
		}

		private IEnumerator WaitUntilStep(Func<bool> condition)
		{
			while (!condition())
			{
				yield return null;
			}
		}

		public static Sequence Run(MonoBehaviour host, Action<Sequence> setup)
		{
			Sequence sequence = new Sequence(host);
			if (setup != null)
			{
				setup(sequence);
			}
			return sequence.Start();
		}
	}
}
