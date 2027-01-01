using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.UI;
using UnityEngine;

namespace Reception.Data
{
	public class GameState
	{
		public bool expFullNotified;

		public bool levelUpNotified;

		public float timeLeftSeconds;

		public float totalTimeSeconds;

		public SexTempo currentSexTempo;

		public string lastCumshotBodyPart = "";

		public int obedienceLevel = 1;

		public int obedienceExp;

		public bool levelUpThisSession;

		public float orgasm;

		public int lastPussyArousalBand = -1;

		public int refusalStack;

		public bool warningIssued;

		public float refusalDIdleSeconds;

		public bool refusalDActive;

		public bool refusedThisTurn;

		public int orgasmCount;

		public int arousal;

		public bool isAssShaking;

		public bool isInBlowjob;

		public bool isInSex;

		public int blowjobCountThisSession;

		public bool isBlowjobInProgress;

		public DanaPose currentDanaPose;

		public OutfitState currentOutfit;

		public bool spermOnBack;

		public bool spermOnAss;

		public bool spermInManko;

		public bool spermOnBackOnDress;

		public bool spermOnAssOnDress;

		public List<float> spankTimestamps;

		public bool weltsLevel1;

		public bool weltsLevel2;

		public int analClenchCount;

		public bool fartHasOccurred;

		public bool fartAftermathPending;

		public int fartFaceTurnsLeft;

		public bool isCoveringBoobs;

		public bool isCoveringAss;

		public bool isCoveringManko;

		public int cumshotGauge;

		public int workProgress;

		public string lastCommandId;

		public int turnsSinceLastWork;

		public int blockedTurnsRemaining;

		public GuestGameState[] guests;

		public bool suspicionRaisedThisTurn;

		public bool isLewdActThisTurn;

		public bool sneakyFapThisTurn;

		public bool sneakyFapNoticedThisTurn;

		public bool workRateHalved;

		public bool boobsCaressAcceptedThisTurn;

		public float guestTurnAccumulatedSeconds;

		public bool guestServiceMasturbationExprToggle;

		public bool isDanaWiggling;

		public bool reputationDecreased;

		public bool femaleRatioDecreased;

		public bool hasDildo;

		public bool hasVibe;

		public bool dildoAttached;

		public bool vibeAttached;

		public bool vibeOn;

		public bool vibeMeltdown;

		public bool isParadeRest;

		public bool isOrgasming;

		public bool isAfterOrgasm;

		public float afterOrgasmSeconds;

		public bool isDisturbed;

		public const int EXP_PER_LEVEL = 100;

		public string ongoingCommandId;

		public bool isWorkFocused;

		public bool suppressWorkProgressThisTurn;

		public bool skipIdleCounterThisTurn;

		public bool fingerInserted;

		public int autoRedressTopTurns;

		public int autoRedressBotTurns;

		public int autoRedressPrevTopLevel;

		public int autoRedressPrevBotLevel;

		public MasturbationType currentMasturbation;

		public bool masturbationWasStrained;

		public static int MaxObedienceLevel
		{
			get
			{
				bool isDemo = DataManager.IsDemo;
				bool flag = !isDemo;
				int result = 30;
				if (!flag)
				{
					result = 20;
				}
				return result;
			}
		}

		public bool IsOngoingCommand
		{
			get
			{
				bool flag = string.IsNullOrEmpty(ongoingCommandId);
				return (byte)((flag ? 1u : 0u) ^ 1u) != 0;
			}
		}

		public bool IsMasturbating
		{
			get
			{
				bool flag = currentMasturbation < MasturbationType.None;
				bool flag2 = currentMasturbation == MasturbationType.None;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
		}

		// IL (RVA 0xe0128): true for currentMasturbation == Boob(1) || Nipple(3) ||
		// BoobPussy(4) || ((currentMasturbation - 5) == 0) i.e. NipplePussy(5). The final
		// compare is integer sub/ceq (raw IL ldc.i4 5; sub; stloc 4; ldloc 4; ldc.i4 0; ceq),
		// but Cpp2IL typed local 4 as object. The owner pool_v5 candidate compiled the
		// mis-typed shape as `object obj = currentMasturbation - 5; return obj == null;`
		// which boxes the int and is always false, so NipplePussy(5) returned false.
		public bool IsBoobOrNippleMasturbating
		{
			get
			{
				if (currentMasturbation != MasturbationType.Boob && currentMasturbation != MasturbationType.Nipple && currentMasturbation != MasturbationType.BoobPussy)
				{
					return currentMasturbation == MasturbationType.NipplePussy;
				}
				return true;
			}
		}

		// IL (RVA 0xe01bc): true for Pussy(2) || BoobPussy(4) || ((currentMasturbation - 5) == 0)
		// i.e. NipplePussy(5); same integer sub/ceq proof and same boxing defect fixed.
		public bool IsPussyMasturbating
		{
			get
			{
				if (currentMasturbation != MasturbationType.Pussy && currentMasturbation != MasturbationType.BoobPussy)
				{
					return currentMasturbation == MasturbationType.NipplePussy;
				}
				return true;
			}
		}

		public static int GetRageThreshold(int level)
		{
			if (level > 5)
			{
				if (level > 7)
				{
					if (level > 10)
					{
						if (level > 14)
						{
							if (level > 18)
							{
								bool flag = level <= 23;
								int result = 7;
								if (!flag)
								{
									result = -1;
								}
								return result;
							}
							return 6;
						}
						return 5;
					}
					return 4;
				}
				return 3;
			}
			return 2;
		}

		public bool HasGuestAtCounter()
		{
			// HYPOTHESIS: the unresolved field compare == 2 is route1Status == GuestRoute1Status.AtCounter.
			if (guests != null)
			{
				GuestGameState[] array = guests;
				for (int i = 0; i < array.Length; i++)
				{
					GuestGameState guestGameState = array[i];
					if (guestGameState != null && guestGameState.isOccupied && guestGameState.route1Status == GuestRoute1Status.AtCounter)
					{
						return true;
					}
				}
			}
			return false;
		}

		public void MarkLewdAct()
		{
			isLewdActThisTurn = true;
		}

		public void RaiseSuspicion(GuestGameState g, float amount)
		{
			if (g == null || !g.isOccupied)
			{
				return;
			}
			float num = amount + g.suspicion;
			if (!(0f > num))
			{
				if (num > 100f)
				{
					g.suspicion = 100f;
					suspicionRaisedThisTurn = true;
					return;
				}
			}
			else
			{
				num = 0f;
			}
			g.suspicion = num;
			suspicionRaisedThisTurn = true;
		}

		public GameState()
		{
			spankTimestamps = new List<float>();
			guests = new GuestGameState[4];
			hasDildo = true;
			for (int i = 0; i < 4; i++)
			{
				GuestGameState guestGameState = new GuestGameState();
				guestGameState.route1TriggerTime = -1f;
				guestGameState.slotIndex = i + 1;
				guests[i] = guestGameState;
			}
		}

		public ObedienceTier GetTier()
		{
			if (obedienceLevel > 5)
			{
				if (obedienceLevel > 10)
				{
					if (obedienceLevel > 15)
					{
						if (obedienceLevel > 20)
						{
							if (obedienceLevel > 25)
							{
								return ObedienceTier.Tier6;
							}
							return ObedienceTier.Tier5;
						}
						return ObedienceTier.Tier4;
					}
					return ObedienceTier.Tier3;
				}
				return ObedienceTier.Tier2;
			}
			return ObedienceTier.Tier1;
		}

		public ObedienceCategory GetCategory()
		{
			if (obedienceLevel > 5 && obedienceLevel > 10)
			{
				if (obedienceLevel > 15 && obedienceLevel > 20)
				{
					return ObedienceCategory.High;
				}
				return ObedienceCategory.Mid;
			}
			return ObedienceCategory.Low;
		}

		public float GetExpProgress01()
		{
			int num2 = DataManager.IsDemo ? 20 : 30;
			float num;
			if (obedienceLevel < num2)
			{
				num = (float)obedienceExp / 100f;
				if (0f > num)
				{
					return 0f;
				}
				if (num > 1f)
				{
					return 1f;
				}
			}
			else
			{
				num = 1f;
			}
			return num;
		}

		public GuestGameState GetGuest(int slotIndex)
		{
			int num = slotIndex - 1;
			if ((uint)num <= 3u)
			{
				GuestGameState[] array = guests;
				if (array != null)
				{
					return array[num];
				}
				return null;
			}
			return null;
		}

		public void AddExp(int amount)
		{
			if (levelUpThisSession)
			{
				return;
			}
			int num = DataManager.IsDemo ? 20 : 30;
			if (obedienceLevel >= num)
			{
				return;
			}
			int num2 = obedienceExp + amount;
			if (num2 > 100)
			{
				obedienceExp = 100;
				return;
			}
			obedienceExp = num2;
		}

		public bool TryLevelUpOnOrgasm()
		{
			if (!levelUpThisSession)
			{
				int num2 = DataManager.IsDemo ? 20 : 30;
				if (obedienceLevel < num2 && obedienceExp >= 100)
				{
					int num = obedienceLevel + 1;
					obedienceLevel = num;
					obedienceExp = 0;
					levelUpThisSession = true;
					return true;
				}
			}
			return false;
		}

		public void ResetOrgasmAfterClimax()
		{
			if (orgasmCount > 1)
			{
				if (orgasmCount != 2)
				{
					orgasm = 75f;
				}
				else
				{
					orgasm = 50f;
				}
			}
			else
			{
				orgasm = 25f;
			}
		}

		public string FormatOrgasm()
		{
			// IL: `ldstr "{0:F1}%"` then `ldloc 8` (uninitialized object) -> String::Format.
			// HYPOTHESIS: the lost boxed argument is the orgasm field (0..100); restored as
			// $"{orgasm:F1}%". The no-op `(nint)0 == 0` guard in the owner candidate came
			// from a lost unmanaged-memory load (`[1829A6999]`) and was removed.
			if (0f < orgasm)
			{
				if (orgasm < 100f)
				{
					return $"{orgasm:F1}%";
				}
				return "100%";
			}
			return "0%";
		}

		public void ChangePose(DanaPose newPose)
		{
			if (newPose != DanaPose.B2)
			{
				if (currentDanaPose == DanaPose.B2)
				{
					analClenchCount = 0;
				}
				if (newPose != DanaPose.B1)
				{
					goto IL_007f;
				}
			}
			isWorkFocused = false;
			goto IL_007f;
			IL_007f:
			currentDanaPose = newPose;
			OutfitState outfitState = PoseOutfitMapper.MapToPoseValid(newPose, currentOutfit);
			currentOutfit = outfitState;
		}

		public void AddOrgasm(float baseAmount)
		{
			if (0f < baseAmount)
			{
				float num5;
				if (obedienceLevel > 5 && obedienceLevel > 10)
				{
					float num = (float)arousal * 0.0001f;
					float num2 = num * (float)arousal;
					float num3 = (float)arousal * 0.005f;
					float num4 = num2 + num3;
					num5 = num4 + 0.5f;
				}
				else
				{
					float num6 = (float)arousal / 100f;
					num5 = num6 + 1f;
				}
				float num7 = num5 * baseAmount;
				float num8 = num7 + orgasm;
				if (!(0f > num8))
				{
					if (num8 > 100f)
					{
						orgasm = 100f;
						return;
					}
				}
				else
				{
					num8 = 0f;
				}
				orgasm = num8;
				return;
			}
			float num9 = baseAmount + orgasm;
			if (!(0f > num9))
			{
				if (num9 > 100f)
				{
					orgasm = 100f;
					return;
				}
			}
			else
			{
				num9 = 0f;
			}
			orgasm = num9;
		}

		public void ApplyWaitDecay()
		{
			if (!isAfterOrgasm && !dildoAttached && !vibeAttached)
			{
				float num = (float)arousal * 5f;
				float num2 = num / 6f;
				// HYPOTHESIS: unresolved @180405B20 is a float->int rounding call (RoundToInt) on num2.
				int delta = Mathf.RoundToInt(num2) - arousal;
				ChangeArousal(delta);
				float num3 = orgasm * 5f;
				float num4 = num3 / 6f;
				orgasm = num4;
			}
		}

		public void ChangeArousal(int delta)
		{
			int num = arousal + delta;
			// IL: after `arousal + delta`, uninitialized local 1 (declared object) gates the
			// upper-bound branch, and the lower-bound test was lost. HYPOTHESIS: original
			// clamp is [0, 100] (restored by owner candidate; consistent with arousal field usage).
			if (num > 100)
			{
				num = 100;
			}
			else if (num < 0)
			{
				num = 0;
			}
			int prev = arousal;
			arousal = num;
			CheckArousalThreshold(prev, num);
		}

		private void CheckArousalThreshold(int prev, int now)
		{
			// IL: lost `Unmanaged memory load: [1829A699A]` became a tautological
			// `(nint)0 == 0` guard in the owner candidate; removed as a no-op.
			string key;
			if (prev < 50)
			{
				if (now < 50)
				{
					return;
				}
				key = "arousal.threshold.up";
			}
			else
			{
				if (now >= 50)
				{
					return;
				}
				key = "arousal.threshold.down";
			}
			string text = LangManager.T(key);
			if ((object)SystemLog.Instance != null)
			{
				SystemLog.Instance.Add(text, 3);
			}
		}
	}
}
