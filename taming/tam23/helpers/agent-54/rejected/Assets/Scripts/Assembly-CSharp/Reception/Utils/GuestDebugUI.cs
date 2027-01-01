using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;

namespace Reception.Utils
{
	public class GuestDebugUI : MonoBehaviour
	{
		public GuestController guest;

		private Vector2 scroll;

		private unsafe void OnGUI()
		{
			if (guest != null)
			{
				int height = Screen.height;
				GUISkin skin = GUI.skin;
				GUIStyle box = skin.box;
				GUILayout.BeginArea(default(Rect), box);
				GUILayoutOption[] options = Array.Empty<GUILayoutOption>();
				Vector2 scrollPosition = default;
				Vector2 vector = GUILayout.BeginScrollView(scrollPosition, options);
				scroll = vector;
				GUILayoutOption[] options2 = Array.Empty<GUILayoutOption>();
				GUILayout.Label("=== Guest Debug ===", options2);
				for (int i = 1; i <= 4; i++)
				{
					DrawSlotSection(i);
					GUILayout.Space(10f);
				}
				GUILayout.EndScrollView();
				GUILayout.EndArea();
			}
		}

		private void DrawUI()
		{
			GUILayoutOption[] options = default;
			GUILayout.Label("=== Guest Debug ===", options);
			int num = 1;
			do
			{
				DrawSlotSection(num);
				GUILayout.Space(10f);
				num++;
			}
			while (num <= 4);
		}

		private unsafe void DrawSlotSection(int slotIndex)
		{
			GuestSlotState slot;
			if ((object)guest != null)
			{
				slot = guest.GetSlot(slotIndex);
				if (slot == null)
				{
					return;
				}
				object arg = default;
				string text = $"--- Slot {arg} ---";
				GUILayoutOption[] options = Array.Empty<GUILayoutOption>();
				GUILayout.Label(text, options);
				GuestGender guestGender = default;
				object arg2 = guestGender;
				GuestStep guestStep = default;
				object arg3 = guestStep;
				string text2 = $"Gender: {arg2} / Step: {arg3}";
				GUILayoutOption[] options2 = Array.Empty<GUILayoutOption>();
				GUILayout.Label(text2, options2);
				string text3 = slot.step1Face;
				if (slot.step1Face == null)
				{
					text3 = "-";
				}
				string text4 = "Step1Face: " + text3;
				GUILayoutOption[] options3 = Array.Empty<GUILayoutOption>();
				GUILayout.Label(text4, options3);
				string text5 = slot.step2Variant;
				if (slot.step2Variant == null)
				{
					text5 = "-";
				}
				string text6 = "Step2Variant: " + text5;
				GUILayoutOption[] options4 = Array.Empty<GUILayoutOption>();
				GUILayout.Label(text6, options4);
				string text7 = slot.step3Variant;
				if (slot.step3Variant == null)
				{
					text7 = "-";
				}
				string text8 = "Step3Variant: " + text7;
				GUILayoutOption[] options5 = Array.Empty<GUILayoutOption>();
				GUILayout.Label(text8, options5);
				GUILayoutOption[] options6 = Array.Empty<GUILayoutOption>();
				GUILayout.BeginHorizontal(options6);
				GUILayoutOption[] options7 = Array.Empty<GUILayoutOption>();
				bool flag = GUILayout.Button("Spawn F", options7);
				bool flag2 = !flag;
				object obj = 0;
				if (!flag2)
				{
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					guest.SpawnGuest(slotIndex, GuestGender.F);
					obj = 0;
				}
				GUILayoutOption[] options8 = Array.Empty<GUILayoutOption>();
				if (GUILayout.Button("Spawn M", options8))
				{
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					guest.SpawnGuest(slotIndex, GuestGender.M);
					obj = 0;
				}
				GUILayoutOption[] options9 = Array.Empty<GUILayoutOption>();
				if (GUILayout.Button("Remove", options9))
				{
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					guest.RemoveSlot(slotIndex);
				}
				GUILayout.EndHorizontal();
				if (!slot.IsOccupied)
				{
					return;
				}
				if (slot.step == GuestStep.Step1)
				{
					GUILayoutOption[] options10 = Array.Empty<GUILayoutOption>();
					GUILayout.Label("Step1 Face:", options10);
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					List<string> step1FaceNames = guest.GetStep1FaceNames(slot.gender, slotIndex);
					if (step1FaceNames == null)
					{
						goto IL_0c68;
					}
					GUILayoutOption[] options11 = Array.Empty<GUILayoutOption>();
					GUILayout.BeginHorizontal(options11);
					int num2 = 0;
					List<string>.Enumerator enumerator = step1FaceNames.GetEnumerator();
					try
					{
						while (enumerator.MoveNext())
						{
							string text9 = enumerator.Current;
							GUILayoutOption[] array = new GUILayoutOption[1];
							array[0] = GUILayout.Width(75f);
							if (GUILayout.Button(text9, array))
							{
								if ((object)guest == null)
								{
									throw new NullReferenceException();
								}
								guest.SetStep1Face(slotIndex, text9);
							}
							num2++;
							if (num2 >= 4)
							{
								GUILayout.EndHorizontal();
								GUILayoutOption[] options12 = Array.Empty<GUILayoutOption>();
								GUILayout.BeginHorizontal(options12);
								num2 = 0;
							}
						}
					}
					finally
					{
						enumerator.Dispose();
					}
					GUILayout.EndHorizontal();
				}
				goto IL_0581;
			}
			goto IL_0c68;
			IL_0c68:
			throw new NullReferenceException();
			IL_0581:
			GUILayoutOption[] options13 = Array.Empty<GUILayoutOption>();
			GUILayout.Label("Go to Step2:", options13);
			GUILayoutOption[] options14 = Array.Empty<GUILayoutOption>();
			GUILayout.BeginHorizontal(options14);
			object arg4 = default;
			string text10 = $"1-{arg4}";
			GUILayoutOption[] options15 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button(text10, options15))
			{
				object arg5 = default;
				string variant = $"1-{arg5}";
				guest.SetStep2(slotIndex, variant);
			}
			GUILayoutOption[] options16 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("2 (counter)", options16))
			{
				if ((object)guest == null)
				{
					goto IL_0c68;
				}
				guest.SetStep2(slotIndex, "2");
			}
			GUILayoutOption[] options17 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("Back to Step1", options17))
			{
				if ((object)guest == null)
				{
					goto IL_0c68;
				}
				guest.SpawnGuest(slotIndex, slot.gender);
			}
			GUILayout.EndHorizontal();
			GUILayoutOption[] options18 = Array.Empty<GUILayoutOption>();
			GUILayout.Label("Go to Step3:", options18);
			if (slot.gender != GuestGender.F)
			{
				GUILayoutOption[] options19 = Array.Empty<GUILayoutOption>();
				GUILayout.BeginHorizontal(options19);
				GUILayoutOption[] options20 = Array.Empty<GUILayoutOption>();
				if (GUILayout.Button("M", options20))
				{
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					bool flag6 = guest.TryEnterStep3(slotIndex, "M");
				}
				GUILayoutOption[] options21 = Array.Empty<GUILayoutOption>();
				if (GUILayout.Button("MyDick", options21))
				{
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					bool flag7 = guest.TryEnterStep3(slotIndex, "M_MyDick");
				}
				GUILayout.EndHorizontal();
				GUILayoutOption[] options22 = Array.Empty<GUILayoutOption>();
				GUILayout.BeginHorizontal(options22);
				GUILayoutOption[] options23 = Array.Empty<GUILayoutOption>();
				if (GUILayout.Button("GrabBoob", options23))
				{
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					bool flag8 = guest.TryEnterStep3(slotIndex, "M_GrabBoob");
				}
				GUILayoutOption[] options24 = Array.Empty<GUILayoutOption>();
				if (GUILayout.Button("SuckBoob", options24))
				{
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					bool flag9 = guest.TryEnterStep3(slotIndex, "M_SuckBoob");
				}
				GUILayout.EndHorizontal();
			}
			else
			{
				GUILayoutOption[] options25 = Array.Empty<GUILayoutOption>();
				if (GUILayout.Button("F (idle)", options25))
				{
					if ((object)guest == null)
					{
						goto IL_0c68;
					}
					bool flag10 = guest.TryEnterStep3(slotIndex, "F");
				}
			}
			if (slot.step != GuestStep.Step3 || slot.gender != GuestGender.M)
			{
				return;
			}
			GUILayoutOption[] options26 = Array.Empty<GUILayoutOption>();
			GUILayout.Label("Change Step3 variant:", options26);
			GUILayoutOption[] options27 = Array.Empty<GUILayoutOption>();
			GUILayout.BeginHorizontal(options27);
			GUILayoutOption[] options28 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("M", options28))
			{
				if ((object)guest == null)
				{
					goto IL_0c68;
				}
				guest.SetStep3Variant(slotIndex, "M");
			}
			GUILayoutOption[] options29 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("MyDick", options29))
			{
				if ((object)guest == null)
				{
					goto IL_0c68;
				}
				guest.SetStep3Variant(slotIndex, "M_MyDick");
			}
			GUILayout.EndHorizontal();
			GUILayoutOption[] options30 = Array.Empty<GUILayoutOption>();
			GUILayout.BeginHorizontal(options30);
			GUILayoutOption[] options31 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("GrabBoob", options31))
			{
				if ((object)guest == null)
				{
					goto IL_0c68;
				}
				guest.SetStep3Variant(slotIndex, "M_GrabBoob");
			}
			GUILayoutOption[] options32 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("SuckBoob", options32))
			{
				if ((object)guest == null)
				{
					goto IL_0c68;
				}
				guest.SetStep3Variant(slotIndex, "M_SuckBoob");
			}
			GUILayout.EndHorizontal();
		}
	}
}
