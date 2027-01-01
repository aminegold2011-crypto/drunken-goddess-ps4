using Reception.Data;
using UnityEngine;

// tam23 helper override (agent-55) - full-file reconstruction of
// Reception/Controllers/DanaExpressionRotator.cs from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9) and the
// Cpp2IL-lifted IL dump (SHA-256 e2e2d629f591be67f5fd331058c09fe53d416515ac8530259a865f069adc3800):
//   Awake  RVA 0x0ffa08 (IL size 81 B)
//   Update RVA 0x0ffa68 (IL size 1914 B)
//   .ctor  RVA 0x1001f0 (IL size 7 B)
// IL evidence kept in the reconstruction:
//   - guards: GameStateManager.Instance == null -> return; State == null or dana == null -> return.
//   - mode change: currentMode = GetRotationMode(state); rotationIndex = 0;
//     nextRotateAt = Time.time + 5f; if currentMode == None -> return; else ApplyResolvedExpression().
//   - same mode: None -> return; nextRotateAt > Time.time -> return;
//     dana.IsTemporaryExpressionActive -> return; nextRotateAt = Time.time + 5f.
//   - Sex: token = GetSexRotationToken(rotationIndex + 1, state.orgasm); when the nullable has a
//     value rotationIndex++ and ApplyTokens(token).
//   - Masturbation: rotationIndex++; ConvertCategory(state.GetCategory()) and
//     GetArousalLevel(state.arousal); GetMasturbationRotationToken(rotationIndex, sub, arousal);
//     ApplyTokens(token).
//   - GuestServiceMasturbation: state.guestServiceMasturbationExprToggle = !flag;
//     ApplyResolvedExpression().
// HYPOTHESIS tags (also marked inline at the reconstructed sites):
//   - The Cpp2IL switch dispatch for rotationMode is corrupted: the Masturbation body at IL offset
//     0x1bf sits behind an always-false branch because the mode==Sex flag is tested twice. Restored
//     as a plain if-chain in enum order Sex / Masturbation / GuestServiceMasturbation.
//   - The recovered Update body contains inlined copies of the public ExpressionResolver helpers
//     (orgasm thresholds 30/55/85 with Low/Mid/High arrays, ConvertCategory, GetArousalLevel,
//     GetMasturbationRotationToken array indexing and field loads). ExpressionResolver exposes
//     public static methods with identical logic, so the override calls those instead of touching
//     the private rotation arrays.
//   - The lifted sex-token nullable check (Cpp2IL pointer/nullable artefacts) is restored as
//     Nullable<ExpressionTokens>.HasValue.
namespace Reception.Controllers
{
	public class DanaExpressionRotator : MonoBehaviour
	{
		public DanaController dana;

		private const float RotateInterval = 5f;

		private ExpressionRotationMode currentMode;

		private int rotationIndex;

		private float nextRotateAt;

		private void Awake()
		{
			if (dana == null)
			{
				dana = Object.FindFirstObjectByType<DanaController>();
			}
		}

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if (gameStateManager == null)
			{
				return;
			}
			GameState state = gameStateManager.State;
			if (state == null || dana == null)
			{
				return;
			}
			ExpressionRotationMode rotationMode = ExpressionResolver.GetRotationMode(state);
			if (rotationMode != currentMode)
			{
				currentMode = rotationMode;
				rotationIndex = 0;
				nextRotateAt = Time.time + RotateInterval;
				if (currentMode == ExpressionRotationMode.None)
				{
					return;
				}
				dana.ApplyResolvedExpression();
				return;
			}
			if (rotationMode == ExpressionRotationMode.None)
			{
				return;
			}
			if (nextRotateAt > Time.time)
			{
				return;
			}
			if (dana.IsTemporaryExpressionActive)
			{
				return;
			}
			nextRotateAt = Time.time + RotateInterval;

			// HYPOTHESIS: switch dispatch reconstructed from the jump-table targets
			// (Sex body at IL offset 0x356, Masturbation body at 0x1bf, GuestServiceMasturbation at 0x199).
			if (rotationMode == ExpressionRotationMode.Sex)
			{
				// HYPOTHESIS: inlined ExpressionResolver.GetSexRotationToken(rotationIndex + 1, state.orgasm).
				ExpressionTokens? token = ExpressionResolver.GetSexRotationToken(rotationIndex + 1, state.orgasm);
				if (!token.HasValue)
				{
					return;
				}
				rotationIndex++;
				dana.ApplyTokens(token.Value);
				return;
			}
			if (rotationMode == ExpressionRotationMode.Masturbation)
			{
				rotationIndex++;
				// HYPOTHESIS: inlined ConvertCategory / GetArousalLevel / GetMasturbationRotationToken.
				SubmissionLevel sub = ExpressionResolver.ConvertCategory(state.GetCategory());
				ArousalLevel arousal = ExpressionResolver.GetArousalLevel(state.arousal);
				ExpressionTokens token = ExpressionResolver.GetMasturbationRotationToken(rotationIndex, sub, arousal);
				dana.ApplyTokens(token);
				return;
			}
			if (rotationMode == ExpressionRotationMode.GuestServiceMasturbation)
			{
				state.guestServiceMasturbationExprToggle = !state.guestServiceMasturbationExprToggle;
				dana.ApplyResolvedExpression();
			}
		}
	}
}
