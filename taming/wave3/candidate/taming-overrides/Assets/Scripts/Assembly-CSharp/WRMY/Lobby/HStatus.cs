using System;
using System.Collections.Generic;
using System.Globalization;
using System.Runtime.CompilerServices;
using System.Threading;
using UnityEngine;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp.dll
	// (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation):
	//   .cctor 0x1744f4, get_Player 0x1714c4, add/remove_Changed
	//   0x171284/0x1713a4, get_Contacts 0x172ba8, get_LifeEvents 0x173358,
	//   Level 0x171550, LevelFor 0x171624, Ensure 0x171728,
	//   NotifyChanged 0x171f0c, OnMassageTouch 0x171f7c,
	//   OnActionContact 0x171fec, PartFromMassage 0x172100,
	//   Apply 0x172454, Touch 0x172838, IsKissBy 0x17293c,
	//   Kiss 0x1729d8, OnNewDay 0x173c1c, ReadCsv 0x174434,
	//   SplitList 0x174494.  ReadCsv/SplitList are C# iterators; the lifted
	//   compiler-generated <ReadCsv>d__38 / <SplitList>d__39 state machines
	//   are reproduced as yield methods.
	//
	// HYPOTHESIS notes (Cpp2IL lost operand/field loads at these sites):
	//   - Level: the lifted IL starts with an unresolved native call note
	//     (@1804EC260) whose null-check result gates an immediate clamp to 4.
	//     The same unresolved target appears in the raw ILSpy decompiles of
	//     EroUnlocks (IsUnlocked), PCManager, FertilityCycle, FertilityIcon and
	//     HStatusPage.Refresh, consistent with a build/editor unlock-all/
	//     max-level gate.  Restored the observable shipping logic:
	//     null -> 1, Ensure, clamp hsSecurity to 1..4; the debug gate is
	//     omitted (HYPOTHESIS that it is inactive in shipping builds).
	//   - get_Player / Apply: the lift left duplicated null checks and a
	//     placeholder NullReferenceException; restored the plain guards
	//     (`DataManager.instance == null` -> null / return, `nowPlayer == null`
	//     -> return).
	//   - Contacts / LifeEvents: array length at +0x18, string[] elements at
	//     +0x20/+0x28/+0x30/+0x38/+0x40, Contact fields and LifeEvent fields
	//     (id +0x10, parts +0x18, perYear +0x20, min +0x24, max +0x28) were
	//     recovered from the lift's unmanaged-load notes.  Row parsing,
	//     lips/tongue flags, unknown-part warnings, defaults (min >= 1, max >=
	//     min, by = row[2] else "") and dictionary/list insertion match the
	//     lifted checks.
	//   - Ensure: array defaults and the v1/v2 save migrations are IL-backed;
	//     the lift dropped the field operand loads, restored from the note
	//     offsets and PlayerData fields.  hsTouchWhat is ensured before the
	//     hsTouchYear default loop so the "massage" -> currentYear / 1 rule
	//     reads the ensured names.
	//   - OnNewDay: the boxed values for string.Format("[HStatus]
	//     {0}/{1}: {2} +{3}") lost their operand loads in the lift; {2} is
	//     lifeEvent.id (+0x10) and {3} is the rolled amount.  HYPOTHESIS:
	//     {0}/{1} are the current date's month/day (p.currentMonth,
	//     p.currentDay), matching the "M/D" prefix format.  The per-year roll
	//     (Random.value < perYear / 365f), Random.Range(min, max + 1), Touch
	//     per part with what = lifeEvent.id, the log line and the single
	//     Changed invoke when any event fired are IL-confirmed.  The
	//     unresolved @18101C140 site is the LifeEvents foreach enumerator;
	//     @18032B9C0 / @18032C370 are the boxed-argument helpers.  Events
	//     whose parts array is empty are skipped (parts.Length == 0); the
	//     surrounding lifted null branches are Cpp2IL dereference NRE thunks,
	//     not separate source-level guards.
	//   - Apply: the unresolved [1829A6EB7] note is the inlined IsKissBy string
	//     tests; restored as `if (IsKissBy(c.by))` guarding the lips (shallow)
	//     and tongue (deep) Kiss calls.  The lift's dead `text`/`what` local
	//     assignments are compiler artifacts and are omitted.
	//   - Changed: the manifest field is a private static Action backing the
	//     compiler-generated add/remove accessors.  Restored as explicit
	//     Interlocked.CompareExchange accessors over m_Changed so add/remove
	//     behaviour and the untouched baseline consumers' diagnostic form
	//     match; NotifyChanged, Apply and OnNewDay invoke m_Changed.
	//   - Touch: the lift's int32 add stored into an int64 local lost the
	//     widening conversion.  HYPOTHESIS: the source widened before the
	//     addition (`(long)p.hsTouchCount[i] + amount`) so Math.Min(int.MaxValue,
	//     ...) saturates rather than wrapping; restored that form.
	//   - OnActionContact: the pairKey TryGetValue result was replaced by a
	//     constant in the lift; restored `!IsNullOrEmpty(pairKey) &&
	//     TryGetValue(pairKey, out c)` taking precedence over the key lookup.
	//   - PartFromMassage: the lifted string-hash switch comparisons restored
	//     as a switch with the same mapping (back/waist -> 2, arm -> 0,
	//     shoulder -> 1, chest -> 3, leg -> 4, butt -> 5, groin -> 6,
	//     default -1).
	//   - ReadCsv / SplitList: compiler-generated state-machine calls were
	//     unresolved; reproduced as C# iterators preserving the header skip,
	//     '#' comments, Trim, comma/semicolon split and non-empty filters.
	public static class HStatus
	{
		private class Contact
		{
			public int[] parts;

			public bool lips;

			public bool tongue;

			public string by;
		}

		private class LifeEvent
		{
			public string id;

			public int[] parts;

			public float perYear;

			public int min;

			public int max;
		}

		public const int MaxLevel = 4;

		public static readonly float[] LevelAffection = new float[4] { 0f, 10f, 20f, 30f };

		public const int PublicParts = 3;

		public const int Hand = 0;

		public const int Shoulder = 1;

		public const int Back = 2;

		public const int Chest = 3;

		public const int Thigh = 4;

		public const int Butt = 5;

		public const int Pussy = 6;

		public const int Foot = 7;

		public static readonly string[] PartKeys = new string[8] { "hand", "shoulder", "back", "chest", "thigh", "butt", "pussy", "foot" };

		public const string MassageWhat = "massage";

		[CompilerGenerated]
		private static Action m_Changed;

		private static Dictionary<string, Contact> _contacts;

		private static List<LifeEvent> _lifeEvents;

		private static PlayerData Player
		{
			get
			{
				if (DataManager.instance == null)
				{
					return null;
				}
				return DataManager.instance.nowPlayer;
			}
		}

		private static Dictionary<string, Contact> Contacts
		{
			get
			{
				if (_contacts == null)
				{
					_contacts = new Dictionary<string, Contact>();
					foreach (string[] row in ReadCsv("HStatusContacts"))
					{
						Contact contact = new Contact();
						contact.by = ((row.Length > 2) ? row[2] : "");
						List<int> list = new List<int>();
						string list2 = ((row.Length > 1) ? row[1] : "");
						foreach (string text in SplitList(list2))
						{
							if (text == "lips")
							{
								contact.lips = true;
							}
							else if (text == "tongue")
							{
								contact.tongue = true;
							}
							else
							{
								int num = Array.IndexOf(PartKeys, text);
								if (num < 0)
								{
									Debug.LogWarning("[HStatus] HStatusContacts.csv: unknown part '" + text + "' (" + row[0] + ")");
								}
								else
								{
									list.Add(num);
								}
							}
						}
						contact.parts = list.ToArray();
						if (row.Length > 0)
						{
							_contacts[row[0]] = contact;
						}
					}
				}
				return _contacts;
			}
		}

		private static List<LifeEvent> LifeEvents
		{
			get
			{
				if (_lifeEvents == null)
				{
					_lifeEvents = new List<LifeEvent>();
					foreach (string[] row in ReadCsv("HStatusLifeEvents"))
					{
						if (row.Length < 3)
						{
							continue;
						}
						LifeEvent lifeEvent = new LifeEvent();
						lifeEvent.id = row[0];
						List<int> list = new List<int>();
						foreach (string part in SplitList(row[1]))
						{
							int num = Array.IndexOf(PartKeys, part);
							if (num < 0)
							{
								Debug.LogWarning("[HStatus] HStatusLifeEvents.csv: unknown part '" + part + "' (" + lifeEvent.id + ")");
							}
							else
							{
								list.Add(num);
							}
						}
						lifeEvent.parts = list.ToArray();
						float.TryParse(row[2], NumberStyles.Float, CultureInfo.InvariantCulture, out lifeEvent.perYear);
						int result;
						if (row.Length > 3 && int.TryParse(row[3], out result))
						{
							lifeEvent.min = ((result >= 1) ? result : 1);
						}
						else
						{
							lifeEvent.min = 1;
						}
						int result2;
						if (row.Length > 4 && int.TryParse(row[4], out result2))
						{
							lifeEvent.max = ((result2 >= lifeEvent.min) ? result2 : lifeEvent.min);
						}
						else
						{
							lifeEvent.max = lifeEvent.min;
						}
						_lifeEvents.Add(lifeEvent);
					}
				}
				return _lifeEvents;
			}
		}

		public static event Action Changed
		{
			[CompilerGenerated]
			add
			{
				Action action = m_Changed;
				Action action2;
				do
				{
					action2 = action;
					Action value2 = (Action)Delegate.Combine(action2, value);
					action = Interlocked.CompareExchange(ref m_Changed, value2, action2);
				}
				while ((object)action != (object)action2);
			}
			[CompilerGenerated]
			remove
			{
				Action action = m_Changed;
				Action action2;
				do
				{
					action2 = action;
					Action value2 = (Action)Delegate.Remove(action2, value);
					action = Interlocked.CompareExchange(ref m_Changed, value2, action2);
				}
				while ((object)action != (object)action2);
			}
		}

		public static int Level(PlayerData p)
		{
			// HYPOTHESIS: the lifted IL contains an unresolved native call note
			// (@1804EC260) that gates the entry with a null check and returns 4
			// when non-null.  The same unresolved target appears in the
			// owner-reviewed EroUnlocks.IsUnlocked (dropped there), PCManager,
			// FertilityCycle, FertilityIcon and HStatusPage.Refresh, and looks
			// like a build/editor unlock-all gate.  Restored the observable
			// shipping logic: null -> 1, Ensure, clamp hsSecurity to 1..4.
			if (p == null)
			{
				return 1;
			}
			Ensure(p);
			if (p.hsSecurity < 1)
			{
				return 1;
			}
			if (p.hsSecurity > 4)
			{
				return 4;
			}
			return p.hsSecurity;
		}

		public static int LevelFor(float affection)
		{
			int num = 1;
			for (int i = 1; i < LevelAffection.Length; i++)
			{
				if (!(affection < LevelAffection[i]))
				{
					num = i + 1;
				}
			}
			return num;
		}

		public static void Ensure(PlayerData p)
		{
			if (p == null)
			{
				return;
			}
			if (p.hsTouchCount == null || p.hsTouchCount.Length != PartKeys.Length)
			{
				p.hsTouchCount = new int[8] { 62000, 154, 35, 12, 41, 7, 0, 23 };
			}
			if (p.hsTouchMonth == null || p.hsTouchMonth.Length != PartKeys.Length)
			{
				p.hsTouchMonth = new int[8] { 4, 6, 6, 5, 6, 3, 0, 5 };
			}
			if (p.hsTouchDay == null || p.hsTouchDay.Length != PartKeys.Length)
			{
				p.hsTouchDay = new int[8] { 12, 10, 7, 28, 3, 2, 0, 30 };
			}
			if (p.hsTouchWhat == null || p.hsTouchWhat.Length != PartKeys.Length)
			{
				p.hsTouchWhat = new string[8] { "handshake", "manager", "zipper", "stylist", "trainer", "member", "", "taping" };
			}
			if (p.hsTouchYear == null || p.hsTouchYear.Length != PartKeys.Length)
			{
				p.hsTouchYear = new int[PartKeys.Length];
				for (int i = 0; i < PartKeys.Length; i++)
				{
					p.hsTouchYear[i] = ((p.hsTouchWhat[i] == "massage") ? p.currentYear : 1);
				}
			}
			if (p.hsCumCount == null || p.hsCumCount.Length != 4)
			{
				p.hsCumCount = new int[4];
			}
			if (p.hsCumMl == null || p.hsCumMl.Length != 4)
			{
				p.hsCumMl = new int[4];
			}
			if (p.hsVersion < 1)
			{
				p.hsVersion = 1;
				p.orgasms = 1;
				p.nippleMasturbationCount = Math.Max(2, p.nippleMasturbationCount);
				if (p.hsSecurity < 1)
				{
					p.hsSecurity = 1;
				}
				if (p.hsSecurity < 4 && p.eroUnlocked != null)
				{
					p.eroUnlocked.Remove("h_status1");
				}
				if (p.eroNoticePending != null)
				{
					p.eroNoticePending.Remove("h_status1");
				}
			}
			if (p.hsVersion < 2)
			{
				string[] hsTouchWhat = p.hsTouchWhat;
				p.hsVersion = 2;
				if (string.IsNullOrEmpty(hsTouchWhat[2]) && p.hsTouchMonth[2] == 0)
				{
					p.hsTouchMonth[2] = 6;
					p.hsTouchDay[2] = 7;
					p.hsTouchWhat[2] = "zipper";
				}
			}
		}

		public static void NotifyChanged()
		{
			m_Changed?.Invoke();
		}

		public static void OnMassageTouch(string pose, string key, string massagePart)
		{
			Dictionary<string, Contact> contacts = Contacts;
			Contact value;
			contacts.TryGetValue(pose + "/" + key, out value);
			int basePart = PartFromMassage(massagePart);
			Apply(basePart, value);
		}

		public static void OnActionContact(string key, string pairKey = null)
		{
			Contact contact = null;
			if (!string.IsNullOrEmpty(pairKey) && Contacts.TryGetValue(pairKey, out contact))
			{
				Apply(-1, contact);
				return;
			}
			if (string.IsNullOrEmpty(key))
			{
				return;
			}
			if (!Contacts.TryGetValue(key, out contact))
			{
				return;
			}
			Apply(-1, contact);
		}

		public static int PartFromMassage(string part)
		{
			switch (part)
			{
			case "arm":
				return Hand;
			case "shoulder":
				return Shoulder;
			case "back":
			case "waist":
				return Back;
			case "chest":
				return Chest;
			case "leg":
				return Thigh;
			case "butt":
				return Butt;
			case "groin":
				return Pussy;
			default:
				return -1;
			}
		}

		private static void Apply(int basePart, Contact c)
		{
			if (DataManager.instance == null)
			{
				return;
			}
			DataManager instance = DataManager.instance;
			if (instance.nowPlayer == null || (basePart < 0 && c == null))
			{
				return;
			}
			Ensure(instance.nowPlayer);
			if (basePart >= 0)
			{
				Touch(instance.nowPlayer, basePart, "massage", 1);
			}
			if (c != null)
			{
				int[] parts = c.parts;
				for (int i = 0; i < parts.Length; i++)
				{
					if (parts[i] != basePart)
					{
						Touch(instance.nowPlayer, parts[i], "massage", 1);
					}
				}
				if (IsKissBy(c.by))
				{
					if (c.lips)
					{
						Kiss(instance.nowPlayer, false, c.by);
					}
					if (c.tongue)
					{
						Kiss(instance.nowPlayer, true, c.by);
					}
				}
			}
			m_Changed?.Invoke();
		}

		private static void Touch(PlayerData p, int i, string what, int amount)
		{
			p.hsTouchCount[i] = (int)Math.Min(int.MaxValue, (long)p.hsTouchCount[i] + amount);
			p.hsTouchMonth[i] = p.currentMonth;
			p.hsTouchDay[i] = p.currentDay;
			p.hsTouchYear[i] = p.currentYear;
			p.hsTouchWhat[i] = what;
		}

		public static bool IsKissBy(string by)
		{
			if (by != "lips" && by != "tongue")
			{
				return by == "cock";
			}
			return true;
		}

		private static void Kiss(PlayerData p, bool deep, string by)
		{
			if (!deep)
			{
				if (p.hsKissCount < int.MaxValue)
				{
					p.hsKissCount++;
				}
				p.hsKissRecentWhat = by;
				p.hsKissRecentYear = p.currentYear;
				p.hsKissRecentMonth = p.currentMonth;
				p.hsKissRecentDay = p.currentDay;
				return;
			}
			if (p.hsDeepKissCount <= 0 || string.IsNullOrEmpty(p.hsDeepKissFirstWhat))
			{
				p.hsDeepKissFirstWhat = by;
				p.hsDeepKissFirstYear = p.currentYear;
				p.hsDeepKissFirstMonth = p.currentMonth;
				p.hsDeepKissFirstDay = p.currentDay;
			}
			if (p.hsDeepKissCount < int.MaxValue)
			{
				p.hsDeepKissCount++;
			}
			p.hsDeepKissRecentWhat = by;
			p.hsDeepKissRecentYear = p.currentYear;
			p.hsDeepKissRecentMonth = p.currentMonth;
			p.hsDeepKissRecentDay = p.currentDay;
		}

		public static void OnNewDay(PlayerData p)
		{
			if (p == null)
			{
				return;
			}
			Ensure(p);
			bool touched = false;
			foreach (LifeEvent lifeEvent in LifeEvents)
			{
				if (lifeEvent.parts.Length == 0)
				{
					continue;
				}
				if (!(UnityEngine.Random.value < lifeEvent.perYear / 365f))
				{
					continue;
				}
				int amount = UnityEngine.Random.Range(lifeEvent.min, lifeEvent.max + 1);
				foreach (int part in lifeEvent.parts)
				{
					Touch(p, part, lifeEvent.id, amount);
				}
				Debug.Log(string.Format("[HStatus] {0}/{1}: {2} +{3}", p.currentMonth, p.currentDay, lifeEvent.id, amount));
				touched = true;
			}
			if (touched)
			{
				m_Changed?.Invoke();
			}
		}

		private static IEnumerable<string[]> ReadCsv(string resource)
		{
			TextAsset textAsset = Resources.Load<TextAsset>(resource);
			if (textAsset == null)
			{
				Debug.LogWarning("[HStatus] Missing Resources/" + resource + ".csv");
				yield break;
			}
			bool header = true;
			string[] array = textAsset.text.Split('\n', StringSplitOptions.None);
			foreach (string text in array)
			{
				string text2 = text.Trim();
				if (text2.Length == 0 || text2[0] == '#')
				{
					continue;
				}
				if (header)
				{
					header = false;
					continue;
				}
				string[] array2 = text2.Split(',', StringSplitOptions.None);
				for (int i = 0; i < array2.Length; i++)
				{
					array2[i] = array2[i].Trim();
				}
				if (array2.Length > 0 && array2[0].Length > 0)
				{
					yield return array2;
				}
			}
		}

		private static IEnumerable<string> SplitList(string list)
		{
			string[] array = list.Split(';', StringSplitOptions.None);
			foreach (string text in array)
			{
				string text2 = text.Trim();
				if (text2.Length > 0)
				{
					yield return text2;
				}
			}
		}
	}
}
