using System;
using Reception.UI;
using UnityEngine;

namespace Reception.Utils
{
	public class SystemLogTester : MonoBehaviour
	{
		private int counter;

		private void OnGUI()
		{
			int width = Screen.width;
			GUIStyle box = GUI.skin.box;
			GUILayout.BeginArea(new Rect(10f, 10f, width - 20f, 120f), box);
			GUILayout.Label("=== System Log Test ===", Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("Add Log", Array.Empty<GUILayoutOption>()))
			{
				int num = ++counter;
				SystemLog.Log($"Test log #{num} - blah blah");
			}
			if (GUILayout.Button("Long Log", Array.Empty<GUILayoutOption>()))
			{
				int num = ++counter;
				SystemLog.Log($"#{num}: Dana looked at the player with a slightly aroused expression.");
			}
			GUILayout.EndArea();
		}
	}
}
