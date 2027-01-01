using System;
using Cpp2ILInjected;
using Reception.Data;

namespace Reception.Controllers
{
	// tam23 helper agent-54: reconstructed from Assembly-CSharp.dll IL
	// (Reception.Controllers.TouchRefuseCoverRules:
	//  GetRefuseCoverArm RVA 0x11d7b0, GetBaseCoverForCategory RVA 0x11e050,
	//  TryCombineCover RVA 0x11e14c, GetMasturbationRefuseCoverArm RVA 0x11e3bc).
	// HYPOTHESIS comments mark the reconstructed IL-loss sites (unresolved cat
	// jump table and the newobj NullReferenceException null-state paths).
	public static class TouchRefuseCoverRules
	{
		public static string GetRefuseCoverArm(GameState state, string commandId, TouchCategory cat)
		{
			if (state == null)
			{
				// HYPOTHESIS: lifted IL emits `newobj NullReferenceException; ret` for
				// this null-state branch; restore it as returning null.
				return null;
			}
			if (state.IsMasturbating)
			{
				return GetMasturbationRefuseCoverArm(state, commandId, cat);
			}
			DanaPose pose = state.currentDanaPose;
			if (pose == DanaPose.B1 || pose == DanaPose.B2)
			{
				return null;
			}
			if (pose == DanaPose.B)
			{
				if (cat != TouchCategory.Body2)
				{
					return "AssCover";
				}
				return null;
			}
			string baseCover = GetBaseCoverForCategory(commandId, cat, pose);
			if (baseCover == null)
			{
				return null;
			}
			string combined = null;
			if (pose == DanaPose.A || pose == DanaPose.A1 || pose == DanaPose.C)
			{
				combined = TryCombineCover(state, baseCover, pose);
			}
			string result = combined ?? baseCover;
			if (OutfitHelper.IsTopExposed(state.currentOutfit))
			{
				// HYPOTHESIS: lifted IL compares the ValueTuple against I4 0; treating
				// that as Item1 (top) == 0 is the only reading consistent with the
				// separate field checks on Item2 (bottom).
				(int top, int _) = OutfitHelper.ToIndices(state.currentOutfit);
				if (result == "MankoCover" && top == 0)
				{
					return "MankoCover_Gano";
				}
			}
			else if (pose == DanaPose.C)
			{
				if (result == "BoobCover")
				{
					return "BoobCover_ueO";
				}
				if (result == "BoobCover_AssCover")
				{
					return "BoobCover_AssCover_ueO";
				}
				if (result == "BoobCover_MankoCover")
				{
					return "BoobCover_MankoCover_ueO";
				}
			}
			return result;
		}

		private static string GetBaseCoverForCategory(string commandId, TouchCategory cat, DanaPose pose)
		{
			// pose is present in the recovered signature but unused in the lifted body.
			if (commandId == "touch.nipple_play")
			{
				return "BoobCover";
			}
			if (commandId != "touch.spank" && commandId != "touch.face_in_ass")
			{
				if (cat > TouchCategory.Genital3)
				{
					return null;
				}
				// HYPOTHESIS: the cat jump table (`Indirect jump: v87` / table at
				// 0x49D5B0) was not recovered by Cpp2IL. The lifted fallthrough is
				// "AssCover"; any category-specific arms beyond this remain lost.
			}
			return "AssCover";
		}

		private static string TryCombineCover(GameState state, string newCover, DanaPose pose)
		{
			if (state == null)
			{
				// HYPOTHESIS: null-state `newobj NullReferenceException; ret` path.
				return null;
			}
			if (pose == DanaPose.A || pose == DanaPose.A1)
			{
				if ((newCover == "AssCover" && state.isCoveringBoobs) || (newCover == "BoobCover" && state.isCoveringAss))
				{
					return "BoobCover_AssCover";
				}
				return null;
			}
			if (pose == DanaPose.C)
			{
				if ((newCover == "BoobCover" && state.isCoveringManko) || (newCover == "MankoCover" && state.isCoveringBoobs))
				{
					return "BoobCover_MankoCover";
				}
				// IL_01c4-0202: AssCover + isCoveringBoobs also jumps to IL_0224 (BoobCover_AssCover).
				if (newCover == "AssCover" && state.isCoveringBoobs)
				{
					return "BoobCover_AssCover";
				}
				return null;
			}
			return null;
		}

		private static string GetMasturbationRefuseCoverArm(GameState state, string commandId, TouchCategory cat)
		{
			if (state == null)
			{
				// HYPOTHESIS: null-state `newobj NullReferenceException; ret` path.
				return null;
			}
			// HYPOTHESIS: lifted IL compares the ToIndices ValueTuple against I4
			// constants at tuple-level (invalid 8-byte vs 4-byte compare); the Item1
			// (top) reading is the only one consistent with the Item2 (bottom)
			// comparison at IL_0216/IL_062c.
			(int top, int bottom) = OutfitHelper.ToIndices(state.currentOutfit);
			switch (state.currentDanaPose)
			{
			case DanaPose.A:
				return BoobPlayCover(top);
			case DanaPose.A1:
				if (state.currentMasturbation == (MasturbationType)state.currentDanaPose || state.currentMasturbation == MasturbationType.BoobPussy)
				{
					return BoobPlayCover(top);
				}
				if (state.currentMasturbation == MasturbationType.Pussy)
				{
					return MankoPlayCover(top, bottom);
				}
				return null;
			case DanaPose.C:
				if (state.currentMasturbation == MasturbationType.Nipple)
				{
					return "NipplePlay_AssCover";
				}
				if (state.currentMasturbation == MasturbationType.Pussy || state.currentMasturbation == (MasturbationType)state.currentDanaPose)
				{
					return MankoPlayCover(top, bottom);
				}
				return null;
			default:
				return null;
			}
		}

		private static string BoobPlayCover(int top)
		{
			if (top != 0)
			{
				return "BoobPlay_AssCover";
			}
			return "BoobPlay_AssCover_Gano";
		}

		private static string MankoPlayCover(int top, int bottom)
		{
			if (top != 0)
			{
				return "MankoPlay_BoobCover_ueX_sitaX";
			}
			if (bottom != 2)
			{
				return "MankoPlay_BoobCover_Gano_sitaX";
			}
			return "MankoPlay_BoobCover_Gano_sitaO";
		}
	}
}
