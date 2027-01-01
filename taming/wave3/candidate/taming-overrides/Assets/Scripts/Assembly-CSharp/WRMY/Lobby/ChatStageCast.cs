using System;
using UnityEngine;

namespace WRMY.Lobby
{
	[Serializable]
	public class ChatStageCast
	{
		public string cast;

		public Vector2 offset;

		public float scale;

		public Vector2 boxOffset;

		// Reconstructed from recovered Assembly-CSharp.dll IL (ChatStageCast::.ctor RVA 0x14e9a0).
		// offset/boxOffset stay at default(Vector2); only cast and scale get initializers.
		public ChatStageCast()
		{
			cast = "";
			scale = 1f;
		}
	}
}
