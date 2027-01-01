using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;

namespace WRMY.Lobby
{
	public static class ChatStage
	{
		public const string ResourceName = "ChatStageSettings";

		private static ChatStageSettings _settings;

		public static bool Preview;

		public static string PreviewCast;

		public static ChatStageSettings Settings
		{
			get
			{
				if (_settings == null)
				{
					Reload();
				}
				return _settings;
			}
		}

		public static bool Active { get; private set; }

		public static string Cast { get; private set; }

		public static void Reload()
		{
			TextAsset textAsset = Resources.Load<TextAsset>("ChatStageSettings");
			ChatStageSettings settings = null;
			if (textAsset != null)
			{
				string text = textAsset.text;
				ChatStageSettings chatStageSettings = JsonUtility.FromJson<ChatStageSettings>(text);
				if (chatStageSettings != null)
				{
					settings = chatStageSettings;
				}
			}
			if (settings == null)
			{
				settings = new ChatStageSettings();
				settings.chat = new List<ChatStageCast>();
			}
			_settings = settings;
			if (_settings.chat == null)
			{
				_settings.chat = new List<ChatStageCast>();
			}
		}

		public static void Begin(string cast)
		{
			Cast = cast;
			Active = true;
			DialogueManager.SpeakerChanged -= OnSpeaker;
			DialogueManager.SpeakerChanged += OnSpeaker;
		}

		public static void Begin()
		{
			Active = true;
			DialogueManager.SpeakerChanged -= OnSpeaker;
			DialogueManager.SpeakerChanged += OnSpeaker;
		}

		private static void OnSpeaker(string speaker)
		{
			if (speaker != null)
			{
				return;
			}
			Active = false;
			Cast = null;
			DialogueManager.SpeakerChanged -= OnSpeaker;
		}

		public static bool TryGet(string cast, out ChatStageCast layout)
		{
			if (_settings == null)
			{
				Reload();
			}
			if (_settings.chat != null)
			{
				foreach (ChatStageCast item in _settings.chat)
				{
					if (item != null && string.Equals(item.cast, cast, StringComparison.OrdinalIgnoreCase))
					{
						layout = item;
						return true;
					}
				}
			}
			layout = null;
			return false;
		}

		public static Vector2 BoxOffset(string cast)
		{
			if (cast != null && TryGet(cast, out var layout))
			{
				return layout.boxOffset;
			}
			return default(Vector2);
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
		private static void ResetStatics()
		{
			_settings = null;
			Active = false;
			Cast = null;
			Preview = false;
			PreviewCast = null;
			UnityAction<Scene, LoadSceneMode> unityAction = OnSceneLoaded;
			SceneManager.sceneLoaded -= unityAction;
			SceneManager.sceneLoaded += OnSceneLoaded;
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			RectTransform[] array = UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
			for (int i = 0; i < array.Length; i++)
			{
				RectTransform rectTransform = array[i];
				if (!(rectTransform.name == "Dialogue"))
				{
					continue;
				}
				GameObject gameObject = rectTransform.gameObject;
				Scene scene2 = gameObject.scene;
				if (!(scene2 == scene))
				{
					continue;
				}
				if (rectTransform.Find("DialogueText") != null && rectTransform.GetComponent<ChatStageBox>() == null)
				{
					rectTransform.gameObject.AddComponent<ChatStageBox>();
				}
			}
		}
	}
}
