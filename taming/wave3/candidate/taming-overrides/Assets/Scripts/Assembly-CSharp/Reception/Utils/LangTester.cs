using System;
using Reception.Controllers;
using Reception.Data;
using Reception.UI;
using UnityEngine;

namespace Reception.Utils
{
	public class LangTester : MonoBehaviour
	{
		private void OnGUI()
		{
			if (LangManager.Instance == null)
			{
				return;
			}
			int width = Screen.width;
			GUIStyle box = GUI.skin.box;
			GUILayout.BeginArea(new Rect(10f, 10f, width - 20f, 300f), box);
			GUILayout.Label("=== Lang Test ===", Array.Empty<GUILayoutOption>());
			GUILayout.Label($"Current: {LangManager.Instance.CurrentLanguage}", Array.Empty<GUILayoutOption>());
			GUILayout.Space(8f);
			GUILayout.Label("hello: " + LangManager.T("test.hello"), Array.Empty<GUILayoutOption>());
			GUILayout.Label("log: " + LangManager.T("test.log_sample"), Array.Empty<GUILayoutOption>());
			GUILayout.Label("missing: " + LangManager.T("does.not.exist"), Array.Empty<GUILayoutOption>());
			GUILayout.Space(8f);
			if (GUILayout.Button("\u2192 English", Array.Empty<GUILayoutOption>()))
			{
				LangManager.Instance.SetLanguage(LangCode.English);
			}
			if (GUILayout.Button("\u2192 Japanese", Array.Empty<GUILayoutOption>()))
			{
				LangManager.Instance.SetLanguage(LangCode.Japanese);
			}
			if (GUILayout.Button("\u2192 Korean", Array.Empty<GUILayoutOption>()))
			{
				LangManager.Instance.SetLanguage(LangCode.Korean);
			}
			if (GUILayout.Button("\u2192 ChineseTraditional", Array.Empty<GUILayoutOption>()))
			{
				LangManager.Instance.SetLanguage(LangCode.ChineseTraditional);
			}
			if (GUILayout.Button("\u2192 ChineseSimplified", Array.Empty<GUILayoutOption>()))
			{
				LangManager.Instance.SetLanguage(LangCode.ChineseSimplified);
			}
			GUILayout.Space(8f);
			if (GUILayout.Button("Show log (test.log_sample)", Array.Empty<GUILayoutOption>()))
			{
				SystemLog.Log(LangManager.T("test.log_sample"));
			}
			GUILayout.EndArea();
		}
	}
}
