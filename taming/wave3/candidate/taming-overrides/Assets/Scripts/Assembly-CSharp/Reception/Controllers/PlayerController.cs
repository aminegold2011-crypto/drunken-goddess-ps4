using System.Collections.Generic;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public class PlayerController : MonoBehaviour
	{
		private Dictionary<string, PoseGroup> poses;

		private Vector3 stand_b4_originalBodyPos;

		private Vector3 stand_b4_originalArmPos;

		private bool stand_b4_originalsCached;

		private float stand_b4_currentOffsetPixels;

		private PingPongLoop bodyAlternation;

		private readonly Dictionary<string, Vector3> standOverlayOriginalPos;

		public string CurrentPoseName { get; private set; }

		public int CurrentBodyIndex { get; private set; }

		public string CurrentArmName { get; private set; }

		// Reconstructed from the recovered Assembly-CSharp.dll (Cpp2IL-lifted IL
		// plus ILSpy 11.3.0.10298 decompilation):
		//   get_/set_ CurrentPoseName 0x117650/0x117664,
		//   get_/set_ CurrentBodyIndex 0x11767c/0x117690,
		//   get_/set_ CurrentArmName 0x1176a8/0x1176bc, Awake 0x1176d4,
		//   ParseAllPoses 0x1176e8, SetPose 0x117854, SetBodyIndex 0x11797c,
		//   SetArm 0x117cd4, GetCurrentPose 0x117ee8, GetPoseNames 0x117f7c,
		//   GetBodyCount 0x117fe4, GetArmNames 0x1180b8,
		//   StartBodyAlternation 0x118410, StopBodyAlternation 0x1186ec,
		//   SetSexBody 0x11880c, SetStandB4OffsetPixels 0x118b14,
		//   CacheStandB4Originals 0x118dd4, IsStandB4Arm1Combo 0x119148,
		//   RestoreStandB4Original 0x119208, ToggleStandArmOverlay 0x119574,
		//   .ctor 0x11a1b8.
		//
		// The Cpp2IL lift lost several struct (Vector3) dataflows ("Unmanaged
		// memory load: [1829A6B8A]", ldloca of uninitialised temporaries, the
		// pixel-offset vector construction in SetStandB4OffsetPixels and the
		// foreach-over-Transform loop in ToggleStandArmOverlay). Those spots
		// are reconstructed from the surrounding lifted IL and are labelled
		// HYPOTHESIS below. List<T>.GetEnumerator / foreach Dispose calls were
		// replaced by compiler marker notes (addresses 18101C140, 18047AE10,
		// 1803F2F90) and are restored to plain C# foreach loops.

		private void Awake()
		{
			ParseAllPoses();
		}

		private void ParseAllPoses()
		{
			poses.Clear();
			int num = 0;
			int num2 = 0;
			while (num < base.transform.childCount)
			{
				Transform child = base.transform.GetChild(num2);
				GameObject gameObject = child.gameObject;
				PoseGroup value = PoseGroupParser.Parse(gameObject);
				string name = gameObject.name;
				poses[name] = value;
				num2++;
				num = num2;
			}
			int count = poses.Count;
			string arg = string.Join(", ", poses.Keys);
			string text = $"[PlayerController] Parsed {count} poses: {arg}";
			Debug.Log(text);
		}

		public void SetPose(string poseName)
		{
			RestoreStandB4Original();
			if (bodyAlternation != null)
			{
				bodyAlternation.Stop();
			}
			if (poses.ContainsKey(poseName))
			{
				GameObjectUtils.ActivateOnlyChild(base.transform, poseName);
				CurrentPoseName = poseName;
				PoseGroup poseGroup = poses[poseName];
				if (!poseGroup.isSingleImage)
				{
					SetBodyIndex(0);
				}
				else
				{
					CurrentBodyIndex = -1;
					CurrentArmName = null;
				}
			}
			else
			{
				string text = "[PlayerController] Pose '" + poseName + "' not found";
				Debug.LogWarning(text);
			}
		}

		public void SetBodyIndex(int index)
		{
			RestoreStandB4Original();
			PoseGroup currentPose = GetCurrentPose();
			if (currentPose == null || currentPose.isSingleImage)
			{
				return;
			}
			if (index >= 0 && index < currentPose.bodyGroups.Count)
			{
				foreach (BodyArmGroup bodyGroup in currentPose.bodyGroups)
				{
					bodyGroup.body.SetActive(false);
					foreach (GameObject arm in bodyGroup.arms)
					{
						arm.SetActive(false);
					}
				}
				BodyArmGroup bodyArmGroup = currentPose.bodyGroups[index];
				bodyArmGroup.body.SetActive(true);
				CurrentBodyIndex = index;
				if (bodyArmGroup.arms.Count > 0)
				{
					GameObject gameObject = bodyArmGroup.arms[0];
					gameObject.SetActive(true);
					GameObject gameObject2 = bodyArmGroup.arms[0];
					CurrentArmName = gameObject2.name;
				}
				else
				{
					CurrentArmName = null;
				}
			}
			else
			{
				string text = string.Format("[PlayerController] Body index {0} out of range ({1} groups)", index, currentPose.bodyGroups.Count);
				Debug.LogWarning(text);
			}
		}

		public void SetArm(string armName)
		{
			RestoreStandB4Original();
			PoseGroup currentPose = GetCurrentPose();
			if (currentPose == null || currentPose.isSingleImage || CurrentBodyIndex < 0 || CurrentBodyIndex >= currentPose.bodyGroups.Count)
			{
				return;
			}
			BodyArmGroup bodyArmGroup = currentPose.bodyGroups[CurrentBodyIndex];
			bool flag = false;
			foreach (GameObject arm in bodyArmGroup.arms)
			{
				bool flag2 = SingleSlot.NameMatches(arm.name, armName);
				arm.SetActive(flag2);
				if (flag2)
				{
					flag = true;
				}
			}
			if (!flag)
			{
				string text = "[PlayerController] No Arm '" + armName + "' in the current Body group";
				Debug.LogWarning(text);
			}
			else
			{
				CurrentArmName = armName;
			}
		}

		public PoseGroup GetCurrentPose()
		{
			if (!string.IsNullOrEmpty(CurrentPoseName))
			{
				if (poses.TryGetValue(CurrentPoseName, out PoseGroup value))
				{
					return value;
				}
				return null;
			}
			return null;
		}

		public List<string> GetPoseNames()
		{
			return new List<string>(poses.Keys);
		}

		public int GetBodyCount(string poseName)
		{
			if (poses.TryGetValue(poseName, out PoseGroup value) && value != null)
			{
				return value.bodyGroups.Count;
			}
			return 0;
		}

		public List<string> GetArmNames(string poseName, int bodyIndex)
		{
			List<string> list = new List<string>();
			if (poses.TryGetValue(poseName, out PoseGroup value) && bodyIndex >= 0 && bodyIndex < value.bodyGroups.Count)
			{
				BodyArmGroup bodyArmGroup = value.bodyGroups[bodyIndex];
				foreach (GameObject arm in bodyArmGroup.arms)
				{
					list.Add(arm.name);
				}
			}
			return list;
		}

		public void StartBodyAlternation(float interval = 0.5f)
		{
			if (CurrentPoseName == "Player_sex")
			{
				PoseGroup currentPose = GetCurrentPose();
				if (currentPose == null || currentPose.isSingleImage)
				{
					return;
				}
				if (currentPose.bodyGroups.Count >= 2)
				{
					BodyArmGroup bodyArmGroup = currentPose.bodyGroups[0];
					BodyArmGroup bodyArmGroup2 = currentPose.bodyGroups[1];
					// Recovered lifted IL (IL_00b8..IL_0150): outer foreach over
					// bodyGroups (the +0x18 arms load receiver was lost by
					// Cpp2IL), inner foreach over each group's arms calling
					// arm.SetActive(true). No body.SetActive call survived in
					// this loop (possible Cpp2IL loss of the body field load).
					foreach (BodyArmGroup bodyGroup in currentPose.bodyGroups)
					{
						foreach (GameObject arm in bodyGroup.arms)
						{
							arm.SetActive(true);
						}
					}
					if (bodyAlternation == null)
					{
						bodyAlternation = new PingPongLoop(this);
					}
					bodyAlternation.Start(bodyArmGroup.body, bodyArmGroup2.body, interval);
				}
				else
				{
					Debug.LogWarning("[PlayerController] Player_sex has fewer than 2 Body groups, cannot toggle");
				}
			}
			else
			{
				string text = "[PlayerController] StartBodyAlternation is for Player_sex only (current: " + CurrentPoseName + ")";
				Debug.LogWarning(text);
			}
		}

		public void StopBodyAlternation()
		{
			if (bodyAlternation != null)
			{
				bodyAlternation.Stop();
			}
			PoseGroup currentPose = GetCurrentPose();
			if (currentPose != null && !currentPose.isSingleImage)
			{
				List<BodyArmGroup> bodyGroups = currentPose.bodyGroups;
				if (bodyGroups.Count >= 2)
				{
					BodyArmGroup bodyArmGroup = bodyGroups[0];
					bodyArmGroup.body.SetActive(true);
					BodyArmGroup bodyArmGroup2 = currentPose.bodyGroups[1];
					bodyArmGroup2.body.SetActive(false);
				}
			}
		}

		public void SetSexBody(int index)
		{
			if (CurrentPoseName == "Player_sex")
			{
				PoseGroup currentPose = GetCurrentPose();
				if (currentPose != null && !currentPose.isSingleImage && index >= 0 && index < currentPose.bodyGroups.Count)
				{
					for (int i = 0; i < currentPose.bodyGroups.Count; i++)
					{
						BodyArmGroup bodyArmGroup = currentPose.bodyGroups[i];
						bodyArmGroup.body.SetActive(i == index);
					}
					CurrentBodyIndex = index;
					foreach (GameObject arm in currentPose.bodyGroups[index].arms)
					{
						arm.SetActive(true);
					}
				}
				return;
			}
			string text = "[PlayerController] SetSexBody is for Player_sex only (current: " + CurrentPoseName + ")";
			Debug.LogWarning(text);
		}

		private const float StandOffsetPixelsPerUnit = 100f;

		public void SetStandB4OffsetPixels(float pixels)
		{
			if (!IsStandB4Arm1Combo())
			{
				Debug.LogWarning("[PlayerController] SetStandB4OffsetPixels only works with Player_stand + Body[4] + Arm1");
				return;
			}
			CacheStandB4Originals();
			PoseGroup currentPose = GetCurrentPose();
			BodyArmGroup bodyArmGroup = currentPose.bodyGroups[4];
			// HYPOTHESIS: Cpp2IL dropped the Vector3 offset construction (only
			// ldloca of an uninitialised temp survived). The project's pixel
			// convention is 100 pixels per world unit (see GuestController
			// unitDelta = Random.Range(3, 6) / 100f; PlayerDebugUI offers 0..600
			// px), so the offset is applied along +X as pixels / 100f.
			Vector3 offset = new Vector3(pixels / StandOffsetPixelsPerUnit, 0f, 0f);
			Transform transform = bodyArmGroup.body.transform;
			transform.localPosition = stand_b4_originalBodyPos + offset;
			foreach (GameObject arm in bodyArmGroup.arms)
			{
				if (SingleSlot.NameMatches(arm.name, "Arm1"))
				{
					if (arm.activeSelf)
					{
						Transform transform2 = arm.transform;
						transform2.localPosition = stand_b4_originalArmPos + offset;
						break;
					}
				}
			}
			stand_b4_currentOffsetPixels = pixels;
		}

		private void CacheStandB4Originals()
		{
			if (stand_b4_originalsCached)
			{
				return;
			}
			if (!poses.ContainsKey("Player_stand"))
			{
				return;
			}
			PoseGroup poseGroup = poses["Player_stand"];
			if (poseGroup == null)
			{
				return;
			}
			List<BodyArmGroup> bodyGroups = poseGroup.bodyGroups;
			if (bodyGroups.Count <= 4)
			{
				return;
			}
			BodyArmGroup bodyArmGroup = bodyGroups[4];
			Transform transform = bodyArmGroup.body.transform;
			stand_b4_originalBodyPos = transform.localPosition;
			foreach (GameObject arm in bodyArmGroup.arms)
			{
				if (SingleSlot.NameMatches(arm.name, "Arm1"))
				{
					Transform transform2 = arm.transform;
					stand_b4_originalArmPos = transform2.localPosition;
					break;
				}
			}
			stand_b4_originalsCached = true;
		}

		private bool IsStandB4Arm1Combo()
		{
			if (CurrentPoseName == "Player_stand" && CurrentBodyIndex == 4 && !string.IsNullOrEmpty(CurrentArmName))
			{
				return SingleSlot.NameMatches(CurrentArmName, "Arm1");
			}
			return false;
		}

		private void RestoreStandB4Original()
		{
			if (!stand_b4_originalsCached)
			{
				return;
			}
			if (stand_b4_currentOffsetPixels == 0f)
			{
				return;
			}
			if (!poses.ContainsKey("Player_stand"))
			{
				return;
			}
			PoseGroup poseGroup = poses["Player_stand"];
			if (poseGroup == null)
			{
				return;
			}
			List<BodyArmGroup> bodyGroups = poseGroup.bodyGroups;
			if (bodyGroups.Count <= 4)
			{
				return;
			}
			BodyArmGroup bodyArmGroup = bodyGroups[4];
			Transform transform = bodyArmGroup.body.transform;
			transform.localPosition = stand_b4_originalBodyPos;
			foreach (GameObject arm in bodyArmGroup.arms)
			{
				if (SingleSlot.NameMatches(arm.name, "Arm1"))
				{
					Transform transform2 = arm.transform;
					transform2.localPosition = stand_b4_originalArmPos;
					break;
				}
			}
			stand_b4_currentOffsetPixels = 0f;
		}

		public bool ToggleStandArmOverlay(string overlayName, bool on)
		{
			if (!poses.ContainsKey("Player_stand"))
			{
				return false;
			}
			PoseGroup poseGroup = poses["Player_stand"];
			if (poseGroup == null)
			{
				return false;
			}
			if (poseGroup.bodyGroups.Count <= 4)
			{
				return false;
			}
			BodyArmGroup bodyArmGroup = poseGroup.bodyGroups[4];
			List<GameObject> arms = bodyArmGroup.arms;
			foreach (GameObject arm in arms)
			{
				if (!SingleSlot.NameMatches(arm.name, "Arm1"))
				{
					continue;
				}
				foreach (Transform item in arm.transform)
				{
					if (SingleSlot.NameMatches(item.name, overlayName))
					{
						GameObject gameObject = item.gameObject;
						gameObject.SetActive(on);
						SpriteRenderer component = arm.GetComponent<SpriteRenderer>();
						if (component != null)
						{
							component.enabled = !on;
						}
						return true;
					}
				}
			}
			GameObject gameObject2 = null;
			foreach (GameObject arm2 in arms)
			{
				if (SingleSlot.NameMatches(arm2.name, "Arm1"))
				{
					gameObject2 = arm2;
					break;
				}
			}
			foreach (GameObject arm3 in arms)
			{
				if (!SingleSlot.NameMatches(arm3.name, overlayName))
				{
					continue;
				}
				if (on)
				{
					if (!standOverlayOriginalPos.ContainsKey(overlayName))
					{
						standOverlayOriginalPos[overlayName] = arm3.transform.localPosition;
					}
					arm3.transform.localPosition = standOverlayOriginalPos[overlayName];
				}
				else if (standOverlayOriginalPos.TryGetValue(overlayName, out Vector3 value))
				{
					arm3.transform.localPosition = value;
				}
				arm3.SetActive(on);
				if (gameObject2 != null)
				{
					gameObject2.SetActive(!on);
				}
				return true;
			}
			return false;
		}

		public PlayerController()
		{
			poses = new Dictionary<string, PoseGroup>();
			standOverlayOriginalPos = new Dictionary<string, Vector3>();
		}
	}
}
