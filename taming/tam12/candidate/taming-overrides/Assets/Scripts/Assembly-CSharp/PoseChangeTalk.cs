using System;
using System.Collections;
using UnityEngine;
using UnityEngine.UI;

// tam11 override (owner agent-18). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D):
//   get_Instance (RVA 0x88d1c), Awake (0x88d50), OnDestroy (0x88d68),
//   TryPlay (0x88dbc), TalkRoutine factory (0x88f80), TowelOffer factory (0x88ff0),
//   IsUncomfortable (0x89040), ReplyPrefix (0x890d4), RoutePrefix (0x893b0),
//   Pick (0x89514), Say factory (0x89658), .ctor (0x896b8) and the iterator
//   bodies <Say>d__14.MoveNext (RVA 0x1d17a8) and <TalkRoutine>d__8.MoveNext
//   (RVA 0x1d1a20) are recovered from IL.
// Unrecovered items are marked HYPOTHESIS or UNRECOVERED inline below and in
// taming/tam11/MANIFEST.json. No native GameAssembly.dll is available to resolve
// the decompiler's lost operands.
public class PoseChangeTalk : MonoBehaviour
{
	private bool playing;

	public static PoseChangeTalk Instance { get; private set; }

	private void Awake()
	{
		Instance = this;
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	public bool TryPlay(int nextPose, Action proceed)
	{
		if (playing)
		{
			return false;
		}
		if (RageReaction.Instance == null)
		{
			return false;
		}
		// HYPOTHESIS: the recovered IL at IL_0045 lost the native load
		// "Unmanaged memory load: [v64 @ rdi_v1 (UnityEngine.Object)+20]" that follows
		// the non-null RageReaction.Instance check and gates the return-false path.
		// Mapped to RageReaction.Instance.IsPlaying (the only in-progress guard exposed
		// by RageReaction; the sibling predicate mapping for "+20" in tam02's
		// ArinIdleTalk override is an analogy, not proof for this call site).
		if (RageReaction.Instance.IsPlaying)
		{
			return false;
		}
		// The second SleepCutController access (unresolved call @180502850) is the
		// SleepCutController.Instance getter: the preceding IL already null-checked
		// SleepCutController.Instance and the following IL calls get_IsOpen on it.
		SleepCutController sleepCut = SleepCutController.Instance;
		if (sleepCut != null && sleepCut.IsOpen)
		{
			return false;
		}
		StartCoroutine(TalkRoutine(RageReaction.Instance, nextPose, proceed));
		return true;
	}

	private IEnumerator TalkRoutine(RageReaction rage, int nextPose, Action proceed)
	{
		playing = true;
		// IL_0602 writes <IsPlaying>k__BackingField = true and IL_0610 calls
		// SetUILocked(true). RageReaction.BeginTalk() (recovered RVA 0x8b0c0) is
		// exactly those two statements, so call it instead of writing the private
		// IsPlaying setter (CS0272 from another class).
		rage.BeginTalk();

		// The recovered IL branches to an NRE artifact when MassageStateManager.Instance
		// or ArinRequest.Instance is null; use clean null-safe handling instead.
		MassageState state = MassageStateManager.Instance != null ? MassageStateManager.Instance.State : null;
		bool hadOrder = ArinRequest.Instance != null && ArinRequest.Instance.CancelForNext();
		bool obeyedPoseOrder = ArinRequest.Instance != null && ArinRequest.Instance.PoseOrderObeyed;

		// HYPOTHESIS: IL_087e lost the operand of il2cpp_value_box used to build
		// "pose_change_ask_{0}". Mapped to the nextPose argument (the only int in the
		// coroutine that identifies the requested pose transition; no locale tables are
		// available on this host to confirm the key numbering).
		string askKey = $"pose_change_ask_{nextPose}";
		yield return Say(rage, false, askKey);

		PlayerData player = DataManager.instance != null ? DataManager.instance.nowPlayer : null;
		if (player != null && player.smChoice != 0)
		{
			string replyPrefix = ReplyPrefix(state, hadOrder, obeyedPoseOrder);
			string replyKey = Pick(replyPrefix);
			yield return Say(rage, true, replyKey);
		}
		else
		{
			string prefix = null;
			if (obeyedPoseOrder)
			{
				prefix = "request_pose_obey";
			}
			else if (hadOrder)
			{
				prefix = "request_pose_change";
			}
			else if (state != null && MassageState.IsDozingOrAsleep(state.relaxation))
			{
				prefix = "pose_change_reply_dozing";
			}
			if (prefix != null)
			{
				string key = Pick(prefix);
				if (key != null)
				{
					string text = LanguageManager.GetText(key);
					string line = text;
					if (hadOrder)
					{
						// The lost call @180502690 is the ArinRequest.Instance getter
						// (same address appears as ArinRequest.Instance in recovered
						// ActionOrderManager/ArinIdleTalk/RageReaction IL). The following
						// "Unmanaged memory load: [v134 @ rax_v85+188]" is a string read
						// from that ArinRequest instance used as LineFormat.Format's
						// second argument.
						// HYPOTHESIS: mapped to ArinRequest.CancelledOrderParts, the only
						// public string property on ArinRequest describing the cancelled
						// order; the actual backing-field offset could not be resolved.
						string orderText = ArinRequest.Instance != null ? ArinRequest.Instance.CancelledOrderParts : null;
						line = LineFormat.Format(text, orderText);
					}
					rage.ClearLine(rage.playerText, false);
					rage.ClearLine(rage.arinText, false);
					rage.ShowLineText(rage.arinText, line);
					yield return rage.WaitLine();
				}
			}
		}

		// Finish block (IL_0767).
		if (nextPose == 2)
		{
			rage.ClearLine(rage.playerText, false);
			rage.ClearLine(rage.arinText, false);
			rage.ReleaseDialogueFace();
			UIManager ui = UnityEngine.Object.FindFirstObjectByType<UIManager>();
			if (ui != null)
			{
				ui.SetNextButtonLocked(false);
			}
		}
		else
		{
			rage.Finish(true);
		}
		playing = nextPose == 2;
		// The recovered IL branches to an NRE artifact when proceed is null; use a
		// clean null-conditional invoke.
		proceed?.Invoke();
		if (nextPose == 2)
		{
			yield return TowelOffer(rage);
		}
		if (ArinRequest.Instance != null)
		{
			ArinRequest.Instance.IssueAfterPoseChange();
		}
	}

	private IEnumerator TowelOffer(RageReaction rage)
	{
		// UNRECOVERED: <TowelOffer>d__9.MoveNext (RVA 0x1d23a4, code size 0x65) is only a
		// dispatch shell in the recovered DLL: the jump table load
		// ("Unmanaged memory load: [v50 @ rdx_v1+5A9668+...*4]") and indirect jump
		// ("Indirect jump: v52 @ rcx_v3") are unresolved, with a state guard up to 9
		// (so the original coroutine had up to nine yield states). The recovered iterator
		// fields (<body>5__2 BodyPoseController, <ui>5__3 UIManager, <player>5__4
		// PlayerData) and the VoiceReferenceReel keys towel_offer_reply_first_1,
		// towel_offer_reply_1, towel_skip_reply_1 and towel_skip_arin_1 prove the original
		// body was an offer/choice flow touching BodyPoseController.SetTowel/TowelOn,
		// PlayerData.towelCoveredBefore and UIManager, but its control flow, conditions
		// and state transitions are not recoverable from the available artifact.
		// This override intentionally does not invent that flow: it ends immediately so
		// TalkRoutine can still run ArinRequest.Instance.IssueAfterPoseChange().
		Debug.LogWarning("[PoseChangeTalk] TowelOffer body is unrecovered (IL lost its jump table); skipping towel offer.");
		yield break;
	}

	private static bool IsUncomfortable(MassageState state)
	{
		// IL: state == null goes to an NRE artifact; clean equivalent is false.
		if (state == null || !state.lastActionRejected)
		{
			return false;
		}
		return !MassageState.IsDozingOrAsleep(state.relaxation);
	}

	private static string ReplyPrefix(MassageState state, bool hadOrder, bool obeyedPoseOrder)
	{
		if (obeyedPoseOrder)
		{
			PlayerData player = DataManager.instance != null ? DataManager.instance.nowPlayer : null;
			string suffix = null;
			if (player != null)
			{
				if (player.smChoice == 1)
				{
					suffix = "_s";
				}
				else if (player.smChoice == 2)
				{
					suffix = "_m";
				}
			}
			if (suffix != null)
			{
				string candidate = "request_pose_obey" + suffix;
				if (candidate != null && Pick(candidate) != null)
				{
					return candidate;
				}
			}
			// IL_01fa fallback (also used when DataManager/nowPlayer is null, where the
			// recovered IL had an NRE artifact).
			return "request_pose_obey";
		}
		if (hadOrder)
		{
			return "request_pose_change";
		}
		// The recovered IL goes to an NRE artifact when state is null.
		if (state == null)
		{
			return "pose_change_reply";
		}
		if (state.lastActionRejected && !MassageState.IsDozingOrAsleep(state.relaxation))
		{
			return "pose_change_reply_rage";
		}
		if (MassageState.IsDozingOrAsleep(state.relaxation))
		{
			return "pose_change_reply_dozing";
		}
		PlayerData p = DataManager.instance != null ? DataManager.instance.nowPlayer : null;
		if (p != null)
		{
			if (p.smChoice == 1)
			{
				return "pose_change_reply_s";
			}
			if (p.smChoice == 2)
			{
				return "pose_change_reply_m";
			}
		}
		return "pose_change_reply";
	}

	private static string RoutePrefix(string prefix)
	{
		PlayerData player = DataManager.instance != null ? DataManager.instance.nowPlayer : null;
		if (player == null)
		{
			return prefix;
		}
		string suffix;
		if (player.smChoice == 1)
		{
			suffix = "_s";
		}
		else if (player.smChoice == 2)
		{
			suffix = "_m";
		}
		else
		{
			return prefix;
		}
		string candidate = prefix + suffix;
		if (candidate != null && Pick(candidate) != null)
		{
			return candidate;
		}
		return prefix;
	}

	private static string Pick(string prefix)
	{
		// IL_0105 sets the counter to 0, and the loop increments it while
		// LanguageManager.GetText(<key>) differs from <key> (GetText returns the key
		// itself on a miss). Both boxed index operands and the final boxed pick operand
		// are lost ("Unknown call target operand: il2cpp_value_box"), but the return side
		// is recovered: Random.Range(1, count + 1) and "{0}_{1}" with that pick, so the
		// returned keys are 1-based, matching the 1-based keys in VoiceReferenceReel
		// (request_pose_obey_1, request_pose_change_1, pose_change_reply_dozing_1).
		// HYPOTHESIS: the probe side therefore tests prefix_{count + 1} (1-based), the
		// natural counterpart to the recovered 1-based return index.
		int count = 0;
		while (LanguageManager.GetText($"{prefix}_{count + 1}") != $"{prefix}_{count + 1}")
		{
			count++;
		}
		if (count == 0)
		{
			return null;
		}
		int pick = UnityEngine.Random.Range(1, count + 1);
		return $"{prefix}_{pick}";
	}

	private static IEnumerator Say(RageReaction rage, bool arin, string key)
	{
		if (!string.IsNullOrEmpty(key) && rage != null)
		{
			rage.ClearLine(rage.playerText, false);
			rage.ClearLine(rage.arinText, false);
			if (!arin)
			{
				rage.ShowPlayerLine(key);
			}
			else
			{
				rage.ShowArinLine(key);
			}
			yield return rage.WaitLine();
		}
	}
}
