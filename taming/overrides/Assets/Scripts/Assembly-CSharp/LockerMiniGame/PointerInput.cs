using UnityEngine;
using UnityEngine.InputSystem;

namespace LockerMiniGame
{
	// Reconstructed from recovered Assembly-CSharp.dll IL (RVA 0x14329c..0x1433cc).
	// Cpp2IL rendered the IL2CPP null checks on Pointer.position / Mouse.rightButton as
	// NullReferenceException "return" casts; the original C# is the normal direct access.
	public static class PointerInput
	{
		public static Vector2 Position
		{
			get
			{
				Pointer pointer = Pointer.current;
				if (pointer == null)
				{
					Vector3 mousePosition = Input.mousePosition;
					return mousePosition;
				}
				return pointer.position.ReadValue();
			}
		}

		public static bool RightPressedThisFrame
		{
			get
			{
				Mouse mouse = Mouse.current;
				if (mouse == null)
				{
					return Input.GetMouseButtonDown(1);
				}
				return mouse.rightButton.wasPressedThisFrame;
			}
		}
	}
}
