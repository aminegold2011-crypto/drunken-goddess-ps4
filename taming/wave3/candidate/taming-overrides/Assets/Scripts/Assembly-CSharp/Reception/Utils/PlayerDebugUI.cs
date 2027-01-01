using System;
using System.Collections.Generic;
using Reception.Controllers;
using UnityEngine;

namespace Reception.Utils
{
	public class PlayerDebugUI : MonoBehaviour
	{
		public PlayerController player;

		private string selectedPose;

		private void OnGUI()
		{
			if (player == null)
			{
				return;
			}

			int height = Screen.height;
			GUISkin skin = GUI.skin;
			if (skin == null)
			{
				return;
			}

			GUIStyle box = skin.box;
			GUILayout.BeginArea(new Rect(10f, 10f, 420f, height - 20f), box);

			GUILayout.Label("=== Player Debug ===", Array.Empty<GUILayoutOption>());
			GUILayout.Label("Poses:", Array.Empty<GUILayoutOption>());
			foreach (string poseName in player.GetPoseNames())
			{
				if (GUILayout.Button(poseName, Array.Empty<GUILayoutOption>()))
				{
					player.SetPose(poseName);
					selectedPose = poseName;
				}
			}

			GUILayout.Space(10f);
			if (!string.IsNullOrEmpty(selectedPose))
			{
				GUILayout.Label("Body groups in [" + selectedPose + "]:", Array.Empty<GUILayoutOption>());
				int bodyCount = player.GetBodyCount(selectedPose);
				if (bodyCount > 0)
				{
					for (int i = 0; i < bodyCount; i++)
					{
						if (GUILayout.Button($"Body[{i}]", Array.Empty<GUILayoutOption>()))
						{
							player.SetBodyIndex(i);
						}
					}
				}
				else
				{
					GUILayout.Label("(single image or no Body)", Array.Empty<GUILayoutOption>());
				}

				GUILayout.Space(10f);
				if (player.CurrentBodyIndex >= 0)
				{
					GUILayout.Label($"Arms in Body[{player.CurrentBodyIndex}]:", Array.Empty<GUILayoutOption>());
					List<string> armNames = player.GetArmNames(selectedPose, player.CurrentBodyIndex);
					if (armNames != null && armNames.Count > 0)
					{
						foreach (string armName in armNames)
						{
							if (GUILayout.Button(armName, Array.Empty<GUILayoutOption>()))
							{
								player.SetArm(armName);
							}
						}
					}
					else
					{
						GUILayout.Label("(no Arm)", Array.Empty<GUILayoutOption>());
					}
				}
			}

			GUILayout.Space(10f);
			GUILayout.Label("Body Alternation (Player_sex etc.):", Array.Empty<GUILayoutOption>());
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("Start (0.5s)", Array.Empty<GUILayoutOption>()))
			{
				player.StartBodyAlternation();
			}
			if (GUILayout.Button("Start (0.2s)", Array.Empty<GUILayoutOption>()))
			{
				player.StartBodyAlternation(0.2f);
			}
			if (GUILayout.Button("Stop", Array.Empty<GUILayoutOption>()))
			{
				player.StopBodyAlternation();
			}
			GUILayout.EndHorizontal();

			GUILayout.Space(10f);
			GUILayout.Label("Stand B4+Arm1 Offset (pixels):", Array.Empty<GUILayoutOption>());
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("0", Array.Empty<GUILayoutOption>()))
			{
				player.SetStandB4OffsetPixels(0f);
			}
			if (GUILayout.Button("150", Array.Empty<GUILayoutOption>()))
			{
				player.SetStandB4OffsetPixels(150f);
			}
			if (GUILayout.Button("300", Array.Empty<GUILayoutOption>()))
			{
				player.SetStandB4OffsetPixels(300f);
			}
			if (GUILayout.Button("450", Array.Empty<GUILayoutOption>()))
			{
				player.SetStandB4OffsetPixels(450f);
			}
			if (GUILayout.Button("+600", Array.Empty<GUILayoutOption>()))
			{
				player.SetStandB4OffsetPixels(600f);
			}
			GUILayout.EndHorizontal();

			GUILayout.Space(10f);
			GUILayout.Label($"Current: {player.CurrentPoseName} / Body[{player.CurrentBodyIndex}] / {player.CurrentArmName}", Array.Empty<GUILayoutOption>());
			GUILayout.EndArea();
		}
	}
}
