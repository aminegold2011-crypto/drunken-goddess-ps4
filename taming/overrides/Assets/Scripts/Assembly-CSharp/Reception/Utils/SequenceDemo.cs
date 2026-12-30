using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;

namespace Reception.Utils
{
	public class SequenceDemo : MonoBehaviour
	{
		[Serializable]
		[CompilerGenerated]
		private sealed class _003C_003Ec
		{
			public static readonly _003C_003Ec _003C_003E9;

			public static Action _003C_003E9__4_6;

			public static Action _003C_003E9__5_7;

			static _003C_003Ec()
			{
				_003C_003Ec obj = new _003C_003Ec();
				_003C_003E9 = obj;
			}

			internal void _003CStartDanaFaceSequence_003Eb__4_6()
			{
				Debug.Log("[SequenceDemo] Dana expression sequence done");
			}

			internal void _003CStartGuestSuspicionSequence_003Eb__5_7()
			{
				Debug.Log("[SequenceDemo] Guest suspicion sequence done");
			}
		}

		public DanaController dana;

		public GuestController guest;

		private Sequence currentSeq;

		private void OnGUI()
		{
			int height = Screen.height;
			GUISkin skin = GUI.skin;
			GUIStyle box = skin.box;
			// HYPOTHESIS: Cpp2IL lost the Rect struct literal at IL_0020; debug panel is
			// anchored to the bottom-left of the screen (uses Screen.height).
			GUILayout.BeginArea(new Rect(10f, height - 180f, 360f, 170f), box);
			GUILayout.Label("=== Sequence Demo ===", Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("Dana expression sequence (5s)", Array.Empty<GUILayoutOption>()))
			{
				StartDanaFaceSequence();
			}
			if (GUILayout.Button("Guest suspicion sequence (Slot 1)", Array.Empty<GUILayoutOption>()))
			{
				StartGuestSuspicionSequence();
			}
			if (GUILayout.Button("Stop", Array.Empty<GUILayoutOption>()))
			{
				if (currentSeq != null)
				{
					currentSeq.Stop();
				}
			}
			string text;
			if (currentSeq != null)
			{
				if (currentSeq.IsRunning)
				{
					text = "Running...";
				}
				else if (!currentSeq.IsFinished)
				{
					text = "Stopped";
				}
				else
				{
					text = "Done";
				}
			}
			else
			{
				text = "(none)";
			}
			GUILayout.Label(text, Array.Empty<GUILayoutOption>());
			GUILayout.EndArea();
		}

		private void StartDanaFaceSequence()
		{
			if (!(dana != null))
			{
				return;
			}
			if (currentSeq != null)
			{
				currentSeq.Stop();
			}
			Sequence sequence2 = new Sequence(this);
			currentSeq = sequence2;
			Action action = () =>
			{
				dana.SetEye("1-1");
			};
			Sequence sequence3 = currentSeq.Do(action);
			Action action2 = () =>
			{
				dana.SetMouth("2");
			};
			Sequence sequence4 = sequence3.Do(action2);
			Sequence sequence5 = sequence4.Wait(1f);
			Action action3 = () =>
			{
				dana.SetEye("3-1");
			};
			Sequence sequence6 = sequence5.Do(action3);
			Sequence sequence7 = sequence6.Wait(1f);
			Action action4 = () =>
			{
				dana.SetMouth("4");
			};
			Sequence sequence8 = sequence7.Do(action4);
			Sequence sequence9 = sequence8.Wait(1f);
			Action action5 = () =>
			{
				dana.SetEye("5-1");
			};
			Sequence sequence10 = sequence9.Do(action5);
			Sequence sequence11 = sequence10.Wait(1f);
			Action action6 = () =>
			{
				dana.SetMouth("6");
			};
			Sequence sequence12 = sequence11.Do(action6);
			Sequence sequence13 = sequence12.Wait(1f);
			Action action7 = _003C_003Ec._003C_003E9__4_6;
			if (_003C_003Ec._003C_003E9__4_6 == null)
			{
				action7 = (_003C_003Ec._003C_003E9__4_6 = () =>
				{
					Debug.Log("[SequenceDemo] Dana expression sequence done");
				});
			}
			Sequence sequence14 = sequence13.Do(action7);
			Sequence sequence15 = sequence14.Start();
		}

		private void StartGuestSuspicionSequence()
		{
			if (!(guest != null))
			{
				return;
			}
			if (currentSeq != null)
			{
				currentSeq.Stop();
			}
			GuestSlotState slot = guest.GetSlot(1);
			if (slot == null || !slot.IsOccupied)
			{
				guest.SpawnGuest(1, GuestGender.M);
			}
			Sequence sequence2 = new Sequence(this);
			currentSeq = sequence2;
			Action action = () =>
			{
				guest.SetStep1Face(1, "1");
			};
			Sequence sequence3 = currentSeq.Do(action);
			Sequence sequence4 = sequence3.Wait(2f);
			Action action2 = () =>
			{
				guest.SetStep1Face(1, "1-1");
			};
			Sequence sequence5 = sequence4.Do(action2);
			Sequence sequence6 = sequence5.Wait(2f);
			Action action3 = () =>
			{
				guest.SetStep1Face(1, "1-2");
			};
			Sequence sequence7 = sequence6.Do(action3);
			Sequence sequence8 = sequence7.Wait(2f);
			Action action4 = () =>
			{
				guest.SetStep1Face(1, "1-3");
			};
			Sequence sequence9 = sequence8.Do(action4);
			Sequence sequence10 = sequence9.Wait(2f);
			Action action5 = () =>
			{
				guest.SetStep2(1, "1-1");
			};
			Sequence sequence11 = sequence10.Do(action5);
			Sequence sequence12 = sequence11.Wait(2f);
			Action action6 = () =>
			{
				guest.SetStep2(1, "2");
			};
			Sequence sequence13 = sequence12.Do(action6);
			Sequence sequence14 = sequence13.Wait(2f);
			Action action7 = () =>
			{
				bool flag = guest.TryEnterStep3(1, "M");
			};
			Sequence sequence15 = sequence14.Do(action7);
			Action action8 = _003C_003Ec._003C_003E9__5_7;
			if (_003C_003Ec._003C_003E9__5_7 == null)
			{
				action8 = (_003C_003Ec._003C_003E9__5_7 = () =>
				{
					Debug.Log("[SequenceDemo] Guest suspicion sequence done");
				});
			}
			Sequence sequence16 = sequence15.Do(action8);
			Sequence sequence17 = sequence16.Start();
		}
	}
}
