using System.Collections.Generic;
using UnityEngine;

namespace Reception.Data
{
	public class PoseGroup
	{
		public GameObject root;

		public List<BodyArmGroup> bodyGroups;

		public bool isSingleImage;

		public PoseGroup(GameObject root)
		{
			this.root = root;
			List<BodyArmGroup> list = new List<BodyArmGroup>();
			bodyGroups = list;
			isSingleImage = false;
		}
	}
}
