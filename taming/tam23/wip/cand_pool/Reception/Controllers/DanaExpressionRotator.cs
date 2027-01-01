using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public class DanaExpressionRotator : MonoBehaviour
	{
		public DanaController dana;

		private const float RotateInterval = 5f;

		private ExpressionRotationMode currentMode;

		private int rotationIndex;

		private float nextRotateAt;

		// HYPOTHESIS (IL-loss ledger): the Cpp2IL IL for Update() is corrupted:
		//  - the switch on ExpressionRotationMode lost its jump table (Cpp2IL emitted
		//    an unreachable "if (flag)" duplicate block with a dead second branch);
		//  - the inlined ExpressionResolver.GetSexRotationToken / GetMasturbationRotationToken
		//    bodies lost their array element loads ("Unmanaged memory load" markers) and the
		//    modulo index math became (nint)0 == 0 guards;
		//  - the private ExpressionResolver.SexRotation* / MasturbationRotationExtra arrays
		//    are not accessible from this type in C# (private in metadata).
		// The control flow below is recovered from the surviving IL:
		//  - Awake(): FindFirstObjectByType<DanaController>() when dana is null.
		//  - Update(): early-outs on null GameStateManager / State / dana; mode change resets
		//    rotationIndex and nextRotateAt (Time.time + 5f) and applies ResolveCurrent through
		//    dana.ApplyResolvedExpression(); same-mode branch waits for nextRotateAt, skips while
		//    a temporary expression is active, then:
		//      Sex (1): fetch ExpressionResolver.GetSexRotationToken(rotationIndex, orgasm) and,
		//               when it has a value, increment rotationIndex and ApplyTokens(value);
		//               the 30/55/85 orgasm thresholds and the (index + 1) % 3 selection live in
		//               the public helper (verified against its non-inlined IL in ExpressionResolver).
		//      GuestServiceMasturbation (3): flip state.guestServiceMasturbationExprToggle and
		//               call dana.ApplyResolvedExpression().
		//      Masturbation (2): rotationIndex++, submission = ConvertCategory(state.GetCategory()),
		//               arousal = GetArousalLevel(state.arousal), then the public
		//               ExpressionResolver.GetMasturbationRotationToken(rotationIndex, sub, arousal)
		//               (which yields GetTokens_ShamefulPose for index % 3 == 0, otherwise
		//               MasturbationRotationExtra[index % 3 - 1], the Extra array having length 2).
		//      None (0): return.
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
			GameState gameState = gameStateManager.State;
			if (gameState == null || dana == null)
			{
				return;
			}
			ExpressionRotationMode rotationMode = ExpressionResolver.GetRotationMode(gameState);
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
			// HYPOTHESIS: IL computes Time.time + 5f after the temporary-expression check.
			nextRotateAt = Time.time + RotateInterval;
			switch (rotationMode)
			{
			case ExpressionRotationMode.Sex:
			{
				ExpressionTokens? expressionTokens = ExpressionResolver.GetSexRotationToken(rotationIndex, gameState.orgasm);
				if (expressionTokens.HasValue)
				{
					rotationIndex++;
					dana.ApplyTokens(expressionTokens.Value);
				}
				break;
			}
			case ExpressionRotationMode.Masturbation:
			{
				rotationIndex++;
				SubmissionLevel sub = ExpressionResolver.ConvertCategory(gameState.GetCategory());
				ArousalLevel arousal = ExpressionResolver.GetArousalLevel(gameState.arousal);
				ExpressionTokens tokens = ExpressionResolver.GetMasturbationRotationToken(rotationIndex, sub, arousal);
				dana.ApplyTokens(tokens);
				break;
			}
			case ExpressionRotationMode.GuestServiceMasturbation:
				// HYPOTHESIS: IL toggles the flag and lets ResolveCurrent pick the token.
				gameState.guestServiceMasturbationExprToggle = !gameState.guestServiceMasturbationExprToggle;
				dana.ApplyResolvedExpression();
				break;
			}
		}
	}
}
