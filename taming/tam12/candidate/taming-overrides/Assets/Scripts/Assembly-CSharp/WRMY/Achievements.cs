using System;
using System.Runtime.CompilerServices;
using UnityEngine;

namespace WRMY
{
	public static class Achievements
	{
		public sealed class Def
		{
			public readonly string Id;

			public readonly string SteamApiName;

			public readonly bool InDemo;

			public string TitleKey => "ach." + Id + ".title";

			public string DescKey => "ach." + Id + ".desc";

			public Def(string id, string steamApiName, bool inDemo)
			{
				Id = id;
				SteamApiName = steamApiName;
				InDemo = inDemo;
			}
		}

		public const string MeasureUpper = "measure_upper";

		public const string MeasureLower = "measure_lower";

		public const string EroSecret = "ero_secret";

		public const string HStatus1 = "h_status1";

		public const string HStatus2 = "h_status2";

		public const string Fertility = "fertility";

		public const string LewdBody = "lewd_body";

		public static readonly Def[] All = new Def[7]
		{
			new Def("measure_upper", "ACH_MEASURE_UPPER", inDemo: true),
			new Def("measure_lower", "ACH_MEASURE_LOWER", inDemo: false),
			new Def("ero_secret", "ACH_ERO_SECRET", inDemo: true),
			new Def("h_status1", "ACH_H_STATUS_1", inDemo: true),
			new Def("h_status2", "ACH_H_STATUS_2", inDemo: false),
			new Def("fertility", "ACH_FERTILITY", inDemo: true),
			new Def("lewd_body", "ACH_LEWD_BODY", inDemo: false)
		};

		public static IAchievementBackend Backend = null;

		private const string PrefPrefix = "ach.";

		public static event Action<string> Unlocked;

		public static Def Find(string id)
		{
			Def[] all = All;
			for (int i = 0; i < all.Length; i++)
			{
				Def def = all[i];
				if (def.Id == id)
				{
					return def;
				}
			}
			return null;
		}

		public static bool IsUnlocked(string id)
		{
			string key = "ach." + id;
			int num = PlayerPrefs.GetInt(key, 0);
			return num == 1;
		}

		public static void Unlock(string id)
		{
			Def def = null;
			Def[] all = All;
			for (int i = 0; i < all.Length; i++)
			{
				if (all[i].Id == id)
				{
					def = all[i];
					break;
				}
			}
			if (def == null)
			{
				Debug.LogWarning("[Achievements] Unknown id: " + id);
				return;
			}
			string key = "ach." + id;
			int num = PlayerPrefs.GetInt(key, 0);
			if (num == 1)
			{
				return;
			}
			string key2 = "ach." + id;
			PlayerPrefs.SetInt(key2, 1);
			PlayerPrefs.Save();
			if (Backend != null)
			{
				Backend.Unlock(def.SteamApiName);
			}
			Debug.Log("[Achievements] Unlocked " + id + " (" + def.SteamApiName + ")");
			Unlocked?.Invoke(id);
		}

		public static void SyncToBackend()
		{
			if (Backend == null)
			{
				return;
			}
			Def[] all = All;
			for (int i = 0; i < all.Length; i++)
			{
				Def def = all[i];
				string key = "ach." + def.Id;
				int num = PlayerPrefs.GetInt(key, 0);
				if (num == 1)
				{
					Backend.Unlock(def.SteamApiName);
				}
			}
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Startup()
		{
			Backend = CreateBackend();
			SyncToBackend();
		}

		private static IAchievementBackend CreateBackend()
		{
			return null;
		}
	}
}
