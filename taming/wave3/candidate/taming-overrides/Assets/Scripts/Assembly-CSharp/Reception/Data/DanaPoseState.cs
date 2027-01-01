using Reception.Utils;
using UnityEngine;

namespace Reception.Data
{
	public class DanaPoseState
	{
		public string poseName;

		public GameObject poseRoot;

		public SingleSlot armSlot;

		public GameObject armSingle;

		public bool armIsSingle;

		public MultiToggle spermOnDress;

		public SingleSlot outfitSlot;

		public MultiToggle attachments;

		public GameObject body;

		public SingleSlot headSlot;

		public SingleSlot eyebrowSlot;

		public SingleSlot eyeSlot;

		public SingleSlot mouthSlot;

		public SingleSlot blushSlot;
	}
}
