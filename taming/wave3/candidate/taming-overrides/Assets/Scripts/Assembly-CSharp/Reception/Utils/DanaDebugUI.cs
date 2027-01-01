using System;
using System.Collections.Generic;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;

namespace Reception.Utils
{
	public class DanaDebugUI : MonoBehaviour
	{
		public DanaController dana;

		private Vector2 scroll;

		private void OnGUI()
		{
			if (dana == null)
			{
				return;
			}

			int height = Screen.height;
			GUISkin skin = GUI.skin;
			GUIStyle box = skin.box;
			GUILayout.BeginArea(new Rect(10f, 10f, 420f, height - 20f), box);
			scroll = GUILayout.BeginScrollView(scroll, Array.Empty<GUILayoutOption>());
			DrawUI();
			GUILayout.EndScrollView();
			GUILayout.EndArea();
		}

		private void DrawUI()
		{
			if (dana == null)
			{
				return;
			}

			GUILayout.Label("=== Dana Debug ===", Array.Empty<GUILayoutOption>());
			GUILayout.Label("Poses:", Array.Empty<GUILayoutOption>());
			foreach (string poseName in dana.GetPoseNames())
			{
				if (GUILayout.Button(poseName, Array.Empty<GUILayoutOption>()))
				{
					dana.SetPose(poseName);
				}
			}

			DanaPoseState state = dana.State;
			if (state == null)
			{
				GUILayout.Label("(no pose selected)", Array.Empty<GUILayoutOption>());
				return;
			}

			GUILayout.Space(10f);
			GUILayout.Label("Current pose: " + state.poseName, Array.Empty<GUILayoutOption>());
			GUILayout.Space(8f);

			if (state.armIsSingle)
			{
				GUILayout.Label("Arm: (single image)", Array.Empty<GUILayoutOption>());
			}
			else if (state.armSlot == null)
			{
				GUILayout.Label("Arm: (none or not recognized)", Array.Empty<GUILayoutOption>());
			}
			else
			{
				GUILayout.Label("Arm slot (current: " + state.armSlot.CurrentName + "):", Array.Empty<GUILayoutOption>());
				foreach (string name in state.armSlot.GetAllNames())
				{
					if (GUILayout.Button(name, Array.Empty<GUILayoutOption>()))
					{
						dana.SetArm(name);
					}
				}
			}

			if (state.spermOnDress != null)
			{
				GUILayout.Space(8f);
				GUILayout.Label("Sperm_on_dress (multi):", Array.Empty<GUILayoutOption>());
				foreach (string name in state.spermOnDress.GetAllNames())
				{
					bool active = state.spermOnDress.IsActive(name);
					bool next = GUILayout.Toggle(active, name, Array.Empty<GUILayoutOption>());
					if (next != active)
					{
						dana.ToggleSperm(name, next);
					}
				}
			}

			if (state.outfitSlot != null)
			{
				GUILayout.Space(8f);
				GUILayout.Label("Outfit (current: " + state.outfitSlot.CurrentName + "):", Array.Empty<GUILayoutOption>());
				foreach (string name in state.outfitSlot.GetAllNames())
				{
					if (GUILayout.Button(name, Array.Empty<GUILayoutOption>()))
					{
						dana.SetOutfit(name);
					}
				}
			}

			if (state.attachments != null)
			{
				GUILayout.Space(8f);
				GUILayout.Label("Attachments (multi):", Array.Empty<GUILayoutOption>());
				foreach (string name in state.attachments.GetAllNames())
				{
					bool active = state.attachments.IsActive(name);
					bool next = GUILayout.Toggle(active, name, Array.Empty<GUILayoutOption>());
					if (next != active)
					{
						dana.ToggleAttachment(name, next);
					}
				}
			}

			if (state.headSlot != null)
			{
				GUILayout.Space(8f);
				GUILayout.Label("Head (current: " + state.headSlot.CurrentName + "):", Array.Empty<GUILayoutOption>());
				foreach (string name in state.headSlot.GetAllNames())
				{
					if (GUILayout.Button(name, Array.Empty<GUILayoutOption>()))
					{
						dana.SetHead(name);
					}
				}
			}

			if (state.eyebrowSlot != null)
			{
				GUILayout.Space(8f);
				GUILayout.Label("Eyebrow (current: " + state.eyebrowSlot.CurrentName + "):", Array.Empty<GUILayoutOption>());
				foreach (string name in state.eyebrowSlot.GetAllNames())
				{
					if (GUILayout.Button(name, Array.Empty<GUILayoutOption>()))
					{
						dana.SetEyebrow(name);
					}
				}
			}

			if (state.eyeSlot != null)
			{
				GUILayout.Space(8f);
				GUILayout.Label("Eye (current: " + state.eyeSlot.CurrentName + "):", Array.Empty<GUILayoutOption>());
				foreach (string name in state.eyeSlot.GetAllNames())
				{
					if (GUILayout.Button(name, Array.Empty<GUILayoutOption>()))
					{
						dana.SetEye(name);
					}
				}
			}

			GUILayout.Space(10f);
			GUILayout.Label("Auto Blink:", Array.Empty<GUILayoutOption>());
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("Enable (3~5s)", Array.Empty<GUILayoutOption>()))
			{
				dana.EnableAutoBlinking("Close", 3f, 5f, 0.12f, new string[1] { "4" });
			}
			if (GUILayout.Button("Enable (1~2s)", Array.Empty<GUILayoutOption>()))
			{
				dana.EnableAutoBlinking("Close", 1f, 2f, 0.12f, new string[1] { "4" });
			}
			if (GUILayout.Button("Disable", Array.Empty<GUILayoutOption>()))
			{
				dana.DisableAutoBlinking();
			}
			GUILayout.EndHorizontal();

			if (state.mouthSlot != null)
			{
				GUILayout.Space(8f);
				GUILayout.Label("Mouth (current: " + state.mouthSlot.CurrentName + "):", Array.Empty<GUILayoutOption>());
				foreach (string name in state.mouthSlot.GetAllNames())
				{
					if (GUILayout.Button(name, Array.Empty<GUILayoutOption>()))
					{
						dana.SetMouth(name);
					}
				}
			}

			if (state.blushSlot != null)
			{
				GUILayout.Space(8f);
				string current = state.blushSlot.CurrentName;
				if (current == null)
				{
					current = "(none)";
				}
				GUILayout.Label("Blush (current: " + current + "):", Array.Empty<GUILayoutOption>());
				if (GUILayout.Button("[Clear]", Array.Empty<GUILayoutOption>()))
				{
					dana.ClearBlush();
				}
				foreach (string name in state.blushSlot.GetAllNames())
				{
					if (GUILayout.Button(name, Array.Empty<GUILayoutOption>()))
					{
						dana.SetBlush(name);
					}
				}
			}
		}
	}
}
