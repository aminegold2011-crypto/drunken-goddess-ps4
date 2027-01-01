using System;
using System.Collections.Generic;
using UnityEngine;

namespace WRMY.Lobby
{
	public static class ChatTable
	{
		public struct Pick
		{
			public string file;

			public bool showCharacter;

			public int count;
		}

		public const int Before = 1;

		public const int After = 2;

		public const int Night = 4;

		public const int AnyTime = 7;

		private static readonly ChatEntry[] Talks;

		public static Pick Next(string who)
		{
			Pick result = default(Pick);
			result.file = null;
			PlayerData playerData = null;
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				playerData = instance.nowPlayer;
			}
			if (playerData == null)
			{
				return result;
			}
			ChatState state = State(playerData, who);
			if (state.day != playerData.daysSinceArinArrived || state.shopState != playerData._shopState)
			{
				state.day = playerData.daysSinceArinArrived;
				state.shopState = playerData._shopState;
				state.count = 0;
			}
			state.count++;
			result.count = state.count;
			int num = playerData._shopState;
			if (num < 0)
			{
				num = 0;
			}
			else if (num > 2)
			{
				num = 2;
			}
			int slotMask = 1 << num;
			List<ChatEntry> list = new List<ChatEntry>();
			ChatEntry[] talks = Talks;
			int bestPriority = int.MinValue;
			for (int i = 0; i < talks.Length; i++)
			{
				ChatEntry chatEntry = talks[i];
				if (chatEntry == null)
				{
					continue;
				}
				if (!string.Equals(chatEntry.Who, who, StringComparison.OrdinalIgnoreCase))
				{
					continue;
				}
				if ((chatEntry.Slots & slotMask) == 0)
				{
					continue;
				}
				if (state.count < chatEntry.MinCount || state.count > chatEntry.MaxCount)
				{
					continue;
				}
				if (chatEntry.Once || chatEntry.Event)
				{
					if (playerData.seenTutorials != null)
					{
						string item = "chat:" + chatEntry.File;
						if (playerData.seenTutorials.Contains(item))
						{
							continue;
						}
					}
					if (chatEntry.Event && state.eventDay == playerData.daysSinceArinArrived)
					{
						continue;
					}
				}
				if (chatEntry.When != null)
				{
					// HYPOTHESIS: lifted IL lost the indirect delegate call result;
					// restored as the predicate invocation on the current PlayerData.
					if (!chatEntry.When(playerData))
					{
						continue;
					}
				}
				string path = "Dialogue/" + chatEntry.File;
				TextAsset textAsset = Resources.Load<TextAsset>(path);
				if (textAsset == null)
				{
					Debug.LogWarning("[ChatTable] missing talk file Resources/Dialogue/" + chatEntry.File + ".csv");
					continue;
				}
				if (chatEntry.Priority > bestPriority)
				{
					list.Clear();
					bestPriority = chatEntry.Priority;
				}
				if (chatEntry.Priority == bestPriority)
				{
					list.Add(chatEntry);
				}
			}
			if (list.Count == 0)
			{
				return result;
			}
			List<ChatEntry> candidates = list;
			if (list.Count > 1)
			{
				// HYPOTHESIS: lifted IL shows List.FindAll with a predicate
				// comparing e.File != state.lastFile; restored inline.
				List<ChatEntry> filtered = list.FindAll((ChatEntry e) => e.File != state.lastFile);
				if (filtered.Count > 0)
				{
					candidates = filtered;
				}
			}
			float totalWeight = 0f;
			foreach (ChatEntry entry in candidates)
			{
				float weight = entry.Weight;
				if (weight < 0f)
				{
					weight = 0f;
				}
				totalWeight += weight;
			}
			float roll = UnityEngine.Random.value * totalWeight;
			ChatEntry chosen = candidates[candidates.Count - 1];
			foreach (ChatEntry entry in candidates)
			{
				float weight = entry.Weight;
				if (weight < 0f)
				{
					weight = 0f;
				}
				roll -= weight;
				if (roll < 0f)
				{
					chosen = entry;
					break;
				}
			}
			state.lastFile = chosen.File;
			if (chosen.Once || chosen.Event)
			{
				if (playerData.seenTutorials != null)
				{
					string item = "chat:" + chosen.File;
					if (!playerData.seenTutorials.Contains(item))
					{
						playerData.seenTutorials.Add(item);
					}
				}
				if (chosen.Event)
				{
					state.eventDay = playerData.daysSinceArinArrived;
				}
			}
			result.file = chosen.File;
			result.showCharacter = chosen.ShowCharacter;
			return result;
		}

		public static int CountNow(string who)
		{
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				if (nowPlayer != null)
				{
					ChatState chatState = State(nowPlayer, who);
					if (chatState.day == nowPlayer.daysSinceArinArrived && chatState.shopState == nowPlayer._shopState)
					{
						return chatState.count;
					}
				}
			}
			return 0;
		}

		private static ChatState State(PlayerData p, string who)
		{
			if (p == null)
			{
				throw new NullReferenceException();
			}
			if (p.chatStates == null)
			{
				p.chatStates = new List<ChatState>();
			}
			foreach (ChatState chatState in p.chatStates)
			{
				if (chatState != null && string.Equals(chatState.who, who, StringComparison.OrdinalIgnoreCase))
				{
					return chatState;
				}
			}
			ChatState chatState2 = new ChatState();
			chatState2.day = -1;
			chatState2.lastFile = "";
			chatState2.eventDay = -1;
			chatState2.who = who;
			p.chatStates.Add(chatState2);
			return chatState2;
		}

		static ChatTable()
		{
			Talks = new ChatEntry[]
			{
				new ChatEntry("Dana", "Chat/Dana/annoyed")
				{
					Slots = 7,
					MinCount = 3,
					MaxCount = int.MaxValue,
					Weight = 1f,
					ShowCharacter = true,
					Priority = 100
				},
				new ChatEntry("Dana", "Chat/Dana/ev_construction")
				{
					Slots = 7,
					MinCount = 1,
					MaxCount = int.MaxValue,
					Weight = 1f,
					ShowCharacter = true,
					Event = true,
					Priority = 51,
					When = (PlayerData p) => p != null && p.currentChapter == 1 && !(p.affection < 10f)
				},
				new ChatEntry("Dana", "Chat/Dana/ev_laundry_door")
				{
					Slots = 7,
					MinCount = 1,
					MaxCount = int.MaxValue,
					Weight = 1f,
					ShowCharacter = true,
					Event = true,
					Priority = 50,
					When = (PlayerData p) => p != null && p.currentChapter - 1 == 0
				},
				new ChatEntry("Dana", "Chat/Dana/1")
				{
					Slots = 7,
					MinCount = 1,
					MaxCount = int.MaxValue,
					Weight = 1f,
					ShowCharacter = true
				}
			};
		}
	}
}
