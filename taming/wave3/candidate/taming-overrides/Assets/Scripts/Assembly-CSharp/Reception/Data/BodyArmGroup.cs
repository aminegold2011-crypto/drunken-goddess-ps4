using System.Collections.Generic;
using UnityEngine;

namespace Reception.Data
{
	public class BodyArmGroup
	{
		public GameObject body;

		public List<GameObject> arms;

		public BodyArmGroup(GameObject body)
		{
			this.body = body;
			List<GameObject> list = new List<GameObject>();
			arms = list;
		}
	}
}
