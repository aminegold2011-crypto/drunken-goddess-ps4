using System;
using System.Collections.Generic;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;

namespace Reception.Utils
{
	public class GuestDebugUI : MonoBehaviour
	{
		public GuestController guest;

		private Vector2 scroll;

		private void OnGUI()
		{
			if (guest == null)
			{
				return;
			}
			int height = Screen.height;
			GUISkin skin = GUI.skin;
			GUIStyle box = skin.box;
			GUILayout.BeginArea(new Rect(10f, 10f, 420f, height - 20f), box);
			scroll = GUILayout.BeginScrollView(scroll, Array.Empty<GUILayoutOption>());
			GUILayout.Label("=== Guest Debug ===", Array.Empty<GUILayoutOption>());
			for (int i = 1; i <= 4; i++)
			{
				DrawSlotSection(i);
				GUILayout.Space(10f);
			}
			GUILayout.EndScrollView();
			GUILayout.EndArea();
		}

		private void DrawUI()
		{
			GUILayout.Label("=== Guest Debug ===", Array.Empty<GUILayoutOption>());
			for (int i = 1; i <= 4; i++)
			{
				DrawSlotSection(i);
				GUILayout.Space(10f);
			}
		}

		private void DrawSlotSection(int slotIndex)
		{
			if (guest == null)
			{
				return;
			}
			GuestSlotState slot = guest.GetSlot(slotIndex);
			if (slot == null)
			{
				return;
			}
			GUILayout.Label($"--- Slot {slotIndex} ---", Array.Empty<GUILayoutOption>());
			GUILayout.Label($"Gender: {slot.gender} / Step: {slot.step}", Array.Empty<GUILayoutOption>());
			string text = slot.step1Face;
			if (text == null)
			{
				text = "-";
			}
			GUILayout.Label("Step1Face: " + text, Array.Empty<GUILayoutOption>());
			string text2 = slot.step2Variant;
			if (text2 == null)
			{
				text2 = "-";
			}
			GUILayout.Label("Step2Variant: " + text2, Array.Empty<GUILayoutOption>());
			string text3 = slot.step3Variant;
			if (text3 == null)
			{
				text3 = "-";
			}
			GUILayout.Label("Step3Variant: " + text3, Array.Empty<GUILayoutOption>());
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("Spawn F", Array.Empty<GUILayoutOption>()))
			{
				guest.SpawnGuest(slotIndex, GuestGender.F);
			}
			if (GUILayout.Button("Spawn M", Array.Empty<GUILayoutOption>()))
			{
				guest.SpawnGuest(slotIndex, GuestGender.M);
			}
			if (GUILayout.Button("Remove", Array.Empty<GUILayoutOption>()))
			{
				guest.RemoveSlot(slotIndex);
			}
			GUILayout.EndHorizontal();
			if (!slot.IsOccupied)
			{
				return;
			}
			if (slot.step == GuestStep.Step1)
			{
				GUILayout.Label("Step1 Face:", Array.Empty<GUILayoutOption>());
				List<string> step1FaceNames = guest.GetStep1FaceNames(slot.gender, slotIndex);
				GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
				if (step1FaceNames != null)
				{
					int num = 0;
					foreach (string item in step1FaceNames)
					{
						if (GUILayout.Button(item, new GUILayoutOption[1] { GUILayout.Width(75f) }))
						{
							guest.SetStep1Face(slotIndex, item);
						}
						num++;
						if (num >= 4)
						{
							GUILayout.EndHorizontal();
							GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
							num = 0;
						}
					}
				}
				GUILayout.EndHorizontal();
			}
			GUILayout.Label("Go to Step2:", Array.Empty<GUILayoutOption>());
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			string text4 = $"1-{slotIndex}";
			if (GUILayout.Button(text4, Array.Empty<GUILayoutOption>()))
			{
				guest.SetStep2(slotIndex, $"1-{slotIndex}");
			}
			if (GUILayout.Button("2 (counter)", Array.Empty<GUILayoutOption>()))
			{
				guest.SetStep2(slotIndex, "2");
			}
			if (GUILayout.Button("Back to Step1", Array.Empty<GUILayoutOption>()))
			{
				guest.SpawnGuest(slotIndex, slot.gender);
			}
			GUILayout.EndHorizontal();
			GUILayout.Label("Go to Step3:", Array.Empty<GUILayoutOption>());
			if (slot.gender != GuestGender.F)
			{
				GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
				if (GUILayout.Button("M", Array.Empty<GUILayoutOption>()))
				{
					guest.TryEnterStep3(slotIndex, "M");
				}
				if (GUILayout.Button("MyDick", Array.Empty<GUILayoutOption>()))
				{
					guest.TryEnterStep3(slotIndex, "M_MyDick");
				}
				GUILayout.EndHorizontal();
				GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
				if (GUILayout.Button("GrabBoob", Array.Empty<GUILayoutOption>()))
				{
					guest.TryEnterStep3(slotIndex, "M_GrabBoob");
				}
				if (GUILayout.Button("SuckBoob", Array.Empty<GUILayoutOption>()))
				{
					guest.TryEnterStep3(slotIndex, "M_SuckBoob");
				}
				GUILayout.EndHorizontal();
			}
			else if (GUILayout.Button("F (idle)", Array.Empty<GUILayoutOption>()))
			{
				guest.TryEnterStep3(slotIndex, "F");
			}
			if (slot.step != GuestStep.Step3 || slot.gender != GuestGender.M)
			{
				return;
			}
			GUILayout.Label("Change Step3 variant:", Array.Empty<GUILayoutOption>());
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("M", Array.Empty<GUILayoutOption>()))
			{
				guest.SetStep3Variant(slotIndex, "M");
			}
			if (GUILayout.Button("MyDick", Array.Empty<GUILayoutOption>()))
			{
				guest.SetStep3Variant(slotIndex, "M_MyDick");
			}
			GUILayout.EndHorizontal();
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("GrabBoob", Array.Empty<GUILayoutOption>()))
			{
				guest.SetStep3Variant(slotIndex, "M_GrabBoob");
			}
			if (GUILayout.Button("SuckBoob", Array.Empty<GUILayoutOption>()))
			{
				guest.SetStep3Variant(slotIndex, "M_SuckBoob");
			}
			GUILayout.EndHorizontal();
		}
	}
}
