using System;
using System.Runtime.CompilerServices;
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
			GUILayout.BeginArea(new Rect(10f, 10f, 420f, height - 20f), box);
			GUILayoutOption[] options = Array.Empty<GUILayoutOption>();
			GUILayout.Label("=== Sequence Demo ===", options);
			GUILayoutOption[] options2 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("Dana expression sequence (5s)", options2))
			{
				StartDanaFaceSequence();
			}
			GUILayoutOption[] options3 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("Guest suspicion sequence (Slot 1)", options3))
			{
				StartGuestSuspicionSequence();
			}
			GUILayoutOption[] options4 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("Stop", options4))
			{
				Sequence sequence = currentSeq;
				if (currentSeq != null && sequence.running != null)
				{
					sequence.host.StopCoroutine(sequence.running);
					sequence.running = null;
				}
			}
			string text;
			if (currentSeq != null)
			{
				Sequence sequence2 = currentSeq;
				if (sequence2.running != null)
				{
					text = "Running...";
				}
				else
				{
					bool flag = !sequence2.IsFinished;
					text = "Stopped";
					if (!flag)
					{
						text = "Done";
					}
				}
			}
			else
			{
				text = "(none)";
			}
			GUILayoutOption[] options5 = Array.Empty<GUILayoutOption>();
			GUILayout.Label(text, options5);
			GUILayout.EndArea();
		}

		private void StartDanaFaceSequence()
		{
			if (!(dana != null))
			{
				return;
			}
			Sequence sequence = currentSeq;
			if (currentSeq != null && sequence.running != null)
			{
				sequence.host.StopCoroutine(sequence.running);
				sequence.running = null;
			}
			Sequence sequence2 = new Sequence(this);
			currentSeq = sequence2;
			Sequence sequence3 = currentSeq.Do(() => dana.SetEye("1-1"));
			Sequence sequence4 = sequence3.Do(() => dana.SetMouth("2"));
			Sequence sequence5 = sequence4.Wait(1f);
			Sequence sequence6 = sequence5.Do(() => dana.SetEye("3-1"));
			Sequence sequence7 = sequence6.Wait(1f);
			Sequence sequence8 = sequence7.Do(() => dana.SetMouth("4"));
			Sequence sequence9 = sequence8.Wait(1f);
			Sequence sequence10 = sequence9.Do(() => dana.SetEye("5-1"));
			Sequence sequence11 = sequence10.Wait(1f);
			Sequence sequence12 = sequence11.Do(() => dana.SetMouth("6"));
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
			Sequence sequence = currentSeq;
			if (currentSeq != null && sequence.running != null)
			{
				sequence.host.StopCoroutine(sequence.running);
				sequence.running = null;
			}
			GuestSlotState slot = guest.GetSlot(1);
			if (slot == null || !slot.IsOccupied)
			{
				guest.SpawnGuest(1, GuestGender.M);
			}
			Sequence sequence2 = new Sequence(this);
			currentSeq = sequence2;
			Sequence sequence3 = currentSeq.Do(() => guest.SetStep1Face(1, "1"));
			Sequence sequence4 = sequence3.Wait(2f);
			Sequence sequence5 = sequence4.Do(() => guest.SetStep1Face(1, "1-1"));
			Sequence sequence6 = sequence5.Wait(2f);
			Sequence sequence7 = sequence6.Do(() => guest.SetStep1Face(1, "1-2"));
			Sequence sequence8 = sequence7.Wait(2f);
			Sequence sequence9 = sequence8.Do(() => guest.SetStep1Face(1, "1-3"));
			Sequence sequence10 = sequence9.Wait(2f);
			Sequence sequence11 = sequence10.Do(() => guest.SetStep2(1, "1-1"));
			Sequence sequence12 = sequence11.Wait(2f);
			Sequence sequence13 = sequence12.Do(() => guest.SetStep2(1, "2"));
			Sequence sequence14 = sequence13.Wait(2f);
			Sequence sequence15 = sequence14.Do(() =>
			{
				guest.TryEnterStep3(1, "M");
			});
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
