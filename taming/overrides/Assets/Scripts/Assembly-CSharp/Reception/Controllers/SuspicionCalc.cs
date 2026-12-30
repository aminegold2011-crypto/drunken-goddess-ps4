using System;
using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public static class SuspicionCalc
	{
		public static float CalculateTouchSuspicion(TouchCategory cat, GuestGameState guest, GameState state)
		{
			if (state == null)
			{
				throw new NullReferenceException();
			}
			if (state.currentDanaPose == DanaPose.C1)
			{
				return UnityEngine.Random.Range(1f, 3f);
			}
			float num = OutfitTurnEffects.GetPoseSuspicionMultiplier(state.currentOutfit, state.currentDanaPose) * GetTouchBase(cat);
			if (guest == null)
			{
				throw new NullReferenceException();
			}
			if (guest.route1Status == GuestRoute1Status.AtCounter)
			{
				return num * 3f;
			}
			if (guest.route1Status == GuestRoute1Status.Approaching || guest.route1Status == GuestRoute1Status.Returning)
			{
				return num + num;
			}
			float num2 = num * GetFaceMultiplier(guest.face1State);
			return ApplyIdleMinimum(num2, guest);
		}

		public static float CalculateOrderSuspicion(string commandId)
		{
			if (commandId == "order.uncover_manko")
			{
				return UnityEngine.Random.Range(5f, 7f);
			}
			if (commandId == "order.uncover_boobs" || commandId == "order.uncover_ass")
			{
				return UnityEngine.Random.Range(3f, 5f);
			}
			return UnityEngine.Random.Range(1f, 3f);
		}

		public static bool IsLewdCommand(string commandId, GameState state)
		{
			if (commandId == "order.parade_rest" || commandId == "order.parade_rest_stop")
			{
				if (state == null)
				{
					throw new NullReferenceException();
				}
				if (!OutfitHelper.IsTopExposed(state.currentOutfit))
				{
					return OutfitHelper.IsBotFullyExposed(state.currentOutfit);
				}
				return true;
			}
			switch (commandId)
			{
			case "order.snap_out":
			case "order.B_to_C":
			case "order.B_to_A":
			case "outfit.top_put_on":
			case "order.work_focus":
			case "order.B_decline_blowjob":
			case "order.A_to_C":
			case "order.A_to_B":
			case "main.wait":
			case "order.fellatio_stop":
			case "order.A1_to_A":
			case "order.A_to_A1":
			case "outfit.put_on":
			case "order.C1_to_C":
			case "ongoing.stop_boob":
			case "order.maintain_pose":
			case "order.C_to_C1":
			case "ongoing.stop_nipple":
			case "ongoing.stop_pussy":
			case "order.C_to_A":
			case "outfit.bot_put_on":
			case "order.C_to_B":
				return false;
			default:
				return true;
			}
		}

		public static float CalculateOutfitStateSuspicion(OutfitState outfit, DanaPose pose)
		{
			if (outfit == OutfitState.Off)
			{
				if (pose == DanaPose.C)
				{
					return UnityEngine.Random.Range(10f, 15f);
				}
				return UnityEngine.Random.Range(3f, 5f);
			}
			(int top, int bottom) = OutfitHelper.ToIndices(outfit);
			float num = (top == 0 && bottom == 0) ? UnityEngine.Random.Range(3f, 5f) : 0f;
			float num2 = (bottom == 0 && pose == DanaPose.C) ? UnityEngine.Random.Range(5f, 7f) : 0f;
			if (num < num2)
			{
				num = num2;
			}
			return num;
		}

		private static float ApplyIdleMinimum(float amount, GuestGameState guest)
		{
			if (guest.route1Status != GuestRoute1Status.Approaching && guest.route1Status != GuestRoute1Status.AtCounter && guest.route1Status != GuestRoute1Status.Returning && guest.face1State == GuestFace1State.Idle && 1f > amount)
			{
				return UnityEngine.Random.Range(1f, 2f);
			}
			return amount;
		}

		private static float GetFaceMultiplier(GuestFace1State face)
		{
			switch (face)
			{
			case GuestFace1State.Idle:
				return 0.3f;
			case GuestFace1State.Glance:
				return 0.5f;
			case GuestFace1State.Curious:
				return 1.2f;
			case GuestFace1State.Suspecting:
			case GuestFace1State.Bareta:
				return 1.5f;
			default:
				return 0.3f;
			}
		}

		private static float GetTouchBase(TouchCategory cat)
		{
			// INFERRED: the 6-case jump table bodies at 0x1804879D4 are missing from the
			// recovered ISIL (unresolved indirect jump), so these per-category base values are
			// not observable from the available artifacts. Fallback 0f for invalid values is
			// confirmed from ISIL (ldc.i4 0; ret).
			switch (cat)
			{
			case TouchCategory.Body1:
				return 1f;
			case TouchCategory.Body2:
				return 2f;
			case TouchCategory.Body3:
				return 3f;
			case TouchCategory.Genital1:
				return 4f;
			case TouchCategory.Genital2:
				return 5f;
			case TouchCategory.Genital3:
				return 6f;
			default:
				return 0f;
			}
		}

		public static float GetGuestDistanceMultiplier(GuestGameState guest)
		{
			if (guest.route1Status == GuestRoute1Status.AtCounter)
			{
				return 3f;
			}
			if (guest.route1Status == GuestRoute1Status.Approaching || guest.route1Status == GuestRoute1Status.Returning)
			{
				return 2f;
			}
			return GetFaceMultiplier(guest.face1State);
		}

		public static float CalculateMasturbationSuspicion(int baseAmount, GuestGameState guest, GameState state)
		{
			if (state == null)
			{
				throw new NullReferenceException();
			}
			float num = (float)baseAmount * OutfitTurnEffects.GetPoseSuspicionMultiplier(state.currentOutfit, state.currentDanaPose);
			if (guest == null)
			{
				throw new NullReferenceException();
			}
			if (guest.route1Status == GuestRoute1Status.AtCounter)
			{
				return num * 3f;
			}
			if (guest.route1Status == GuestRoute1Status.Approaching || guest.route1Status == GuestRoute1Status.Returning)
			{
				return num + num;
			}
			float num2 = num * GetFaceMultiplier(guest.face1State);
			return ApplyIdleMinimum(num2, guest);
		}
	}
}
