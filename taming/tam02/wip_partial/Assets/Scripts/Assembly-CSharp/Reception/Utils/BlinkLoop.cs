using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace Reception.Utils
{
	public class BlinkLoop
	{
		[CompilerGenerated]
		private sealed class _003CLoop_003Ed__15 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SingleSlot slot;

			public BlinkLoop _003C_003E4__this;

			public float minInterval;

			public float maxInterval;

			public string blinkName;

			public float blinkDuration;

			object IEnumerator<object>.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			object IEnumerator.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			[DebuggerHidden]
			public _003CLoop_003Ed__15(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_010e: Expected I4, but got I8
				//IL_01bb: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_0055: Expected I4, but got I8
				BlinkLoop blinkLoop = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						if (_003C_003E4__this != null)
						{
							if (_003C_003E4__this.IsSuppressed(blinkLoop.NormalName))
							{
								goto IL_0165;
							}
							if (slot != null)
							{
								slot.Set(blinkName);
								WaitForSeconds waitForSeconds = new WaitForSeconds(blinkDuration);
								_003C_003E2__current = waitForSeconds;
								_003C_003E1__state = 2;
								return true;
							}
						}
						goto IL_01ad;
					}
					if ((nint)obj != 1)
					{
						return false;
					}
				}
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null && slot != null)
				{
					slot.Set(blinkLoop.NormalName);
					goto IL_0165;
				}
				goto IL_01ad;
				IL_01ad:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0165:
				float seconds = UnityEngine.Random.Range(minInterval, maxInterval);
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(seconds);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 1;
				return true;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
			}
		}

		private MonoBehaviour host;

		private Coroutine running;

		public string NormalName { get; set; }

		public bool IsRunning
		{
			get
			{
				bool flag = (nint)running < 0;
				bool flag2 = running == null;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
		}

		public HashSet<string> SuppressOn { get; }

		public BlinkLoop(MonoBehaviour host)
		{
			HashSet<string> hashSet = (HashSet<string>)(object)new HashSet<object>();
			SuppressOn = hashSet;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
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
			_003CLoop_003Ed__15 obj = new _003CLoop_003Ed__15(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.slot = slot;
			obj.blinkName = blinkName;
			float minInterval2 = default;
			obj.minInterval = minInterval2;
			float blinkDuration2 = default;
			obj.blinkDuration = blinkDuration2;
			float maxInterval2 = default;
			obj.maxInterval = maxInterval2;
			Coroutine coroutine = host.StartCoroutine(obj);
			running = coroutine;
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

		[IteratorStateMachine(typeof(_003CLoop_003Ed__15))]
		private IEnumerator Loop(SingleSlot slot, string blinkName, float minInterval, float maxInterval, float blinkDuration)
		{
			_003CLoop_003Ed__15 obj = new _003CLoop_003Ed__15(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.slot = slot;
			obj.blinkName = blinkName;
			obj.minInterval = minInterval;
			float maxInterval2 = default;
			obj.maxInterval = maxInterval2;
			float blinkDuration2 = default;
			obj.blinkDuration = blinkDuration2;
			return obj;
		}

		private unsafe bool IsSuppressed(string normalName)
		{
			//IL_01eb: Expected I4, but got Obj
			//IL_002d: Expected Obj, but got Ref
			//IL_0087: Expected Obj, but got I4
			if (!string.IsNullOrEmpty(normalName))
			{
				if (SuppressOn == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				HashSet<object>.Enumerator enumerator2 = default;
				HashSet<object>.Enumerator enumerator = ((HashSet<object>)(&enumerator2)).GetEnumerator();
				HashSet<object>.Enumerator enumerator3 = default;
				string text = default;
				while (enumerator3.MoveNext())
				{
					if (normalName != text)
					{
						if (normalName == null)
						{
							throw new NullReferenceException();
						}
						object obj = text.Length + 1;
						if (normalName.Length <= (nint)obj || !normalName.StartsWith(text))
						{
							continue;
						}
						char c = normalName[text.Length];
						if (c != '_')
						{
							continue;
						}
						int num = text.Length + 1;
						while (num < normalName.Length)
						{
							char c2 = normalName[num];
							if (c2 >= '0')
							{
								char c3 = normalName[num];
								if (c3 <= '9')
								{
									num++;
									continue;
								}
							}
							goto IL_01fb;
						}
					}
					((HashSet<string>.Enumerator*)(&enumerator3))->Dispose();
					return true;
					IL_01fb:;
				}
				((HashSet<string>.Enumerator*)(&enumerator3))->Dispose();
			}
			return false;
		}
	}
}
