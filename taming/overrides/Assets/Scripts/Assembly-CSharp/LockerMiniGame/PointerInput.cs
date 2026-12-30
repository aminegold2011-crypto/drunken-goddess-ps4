using System;
using UnityEngine;
using UnityEngine.InputSystem;

namespace LockerMiniGame
{
	public static class PointerInput
	{
		public static Vector2 Position
		{
			get
			{
				// Reconstructed from IL: legacy Input.mousePosition fallback returns
				// Vector2 via implicit Vector3->Vector2 conversion (Cpp2IL dropped the
				// conversion; it also emitted an uninitialized local for the result).
				Pointer pointer = Pointer.current;
				if (Pointer.current == null)
				{
					Vector3 mousePosition = Input.mousePosition;
					return mousePosition;
				}
				if (pointer.position != null)
				{
					return pointer.position.ReadValue();
				}
				throw new NullReferenceException();
			}
		}

		public static bool RightPressedThisFrame
		{
			get
			{
				// Reconstructed from IL: legacy GetMouseButtonDown(1) fallback; the
				// NullReferenceException branch is Cpp2IL's encoding of the original
				// throw when Mouse.current.rightButton is missing.
				Mouse mouse = Mouse.current;
				if (Mouse.current == null)
				{
					return Input.GetMouseButtonDown(1);
				}
				if (mouse.rightButton != null)
				{
					return mouse.rightButton.wasPressedThisFrame;
				}
				throw new NullReferenceException();
			}
		}
	}
}
