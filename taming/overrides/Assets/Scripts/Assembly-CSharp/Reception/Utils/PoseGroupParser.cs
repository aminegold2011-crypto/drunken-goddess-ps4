using System.Collections.Generic;
using Reception.Data;
using UnityEngine;

namespace Reception.Utils
{
	public static class PoseGroupParser
	{
		public static PoseGroup Parse(GameObject poseRoot)
		{
			// Reconstructed from PoseGroupParser.Parse IL: iterates poseRoot.transform
			// children in order; "Body*" flushes pending "Arm*" children into a
			// BodyArmGroup (arms.AddRange(pending); bodyGroups.Add; pending.Clear()),
			// other "Arm*" children are queued; if no body groups were found the pose
			// is a single image (isSingleImage = true). Cpp2IL inlined List<T>.Clear
			// (_version++, _size=0, Array.Clear) and List<T>.AddRange, and emitted a
			// bogus `new NullReferenceException()` return for the non-null path.
			PoseGroup poseGroup = new PoseGroup(poseRoot);
			if (!(poseRoot != null))
			{
				return poseGroup;
			}
			List<GameObject> list = new List<GameObject>();
			int num = 0;
			int num2 = 0;
			while (poseRoot.transform != null && num < poseRoot.transform.childCount)
			{
				Transform child = poseRoot.transform.GetChild(num2);
				if ((object)child == null || (object)child.gameObject == null)
				{
					break;
				}
				GameObject gameObject = child.gameObject;
				string name = gameObject.name;
				if (name.StartsWith("Body"))
				{
					BodyArmGroup bodyArmGroup = new BodyArmGroup(gameObject);
					bodyArmGroup.arms.AddRange(list);
					poseGroup.bodyGroups.Add(bodyArmGroup);
					list.Clear();
				}
				else if (name.StartsWith("Arm"))
				{
					list.Add(gameObject);
				}
				num2++;
				num = num2;
			}
			if (poseGroup.bodyGroups.Count == 0)
			{
				poseGroup.isSingleImage = true;
			}
			return poseGroup;
		}

		private static bool IsBody(string name)
		{
			return name != null && name.StartsWith("Body");
		}

		private static bool IsArm(string name)
		{
			return name != null && name.StartsWith("Arm");
		}
	}
}
