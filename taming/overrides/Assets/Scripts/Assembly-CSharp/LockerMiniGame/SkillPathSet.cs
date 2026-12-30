using System;
using Cpp2ILInjected;
using UnityEngine;

namespace LockerMiniGame
{
	[Serializable]
	public class SkillPathSet
	{
		public Sprite[] paths;

		public SkillPathSet()
		{
			Sprite[] array = new Sprite[4];
			paths = array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}
	}
}
