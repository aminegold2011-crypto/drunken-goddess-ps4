using UnityEngine;
using UnityEngine.UI;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   MapHitArea::OnPopulateMesh (RVA 0x16181c), IsRaycastLocationValid (0x161834), .ctor (0x161b60).
// IsRaycastLocationValid control flow preserved from the IL:
//   points == null -> true; points.Length < 3 -> true;
//   RectTransformUtility.ScreenPointToLocalPointInRectangle(rectTransform, screenPoint,
//   eventCamera, out localPoint) false -> false; then a ray-casting loop over points
//   (array length - 1 saved before the loop, loop index compared with points.Length,
//   parity bool toggled by `inside = !inside`), returning the parity bool.
// The lifted IL reads point components at Vector2[] offsets +20 (x) and +24 (y) and
// contains the edge test `(pi.y > p.y) != (pj.y > p.y)` and the intersection formula
// `(pj.x - pi.x) * (p.y - pi.y) / (pj.y - pi.y) + pi.x` compared against localPoint.x.
// HYPOTHESIS: the lifter replaced the float point/localPoint operands with constant 0
// and an uninitialized `obj4`/`localPoint` copy (all compare constants folded to 0
// between the explicit Unmanaged memory load notes); restored as the standard
// point-in-polygon ray cast matching those exact offsets, operations and toggle.
// The dead null check after `Vector2[] array = points` (lifted newobj NRE) is dropped.
namespace WRMY.Lobby
{
	[RequireComponent(typeof(CanvasRenderer))]
	public class MapHitArea : Graphic, ICanvasRaycastFilter
	{
		public Vector2[] points;

		protected override void OnPopulateMesh(VertexHelper vh)
		{
			vh.Clear();
		}

		public bool IsRaycastLocationValid(Vector2 screenPoint, Camera eventCamera)
		{
			if (points == null)
			{
				return true;
			}
			if (points.Length < 3)
			{
				return true;
			}
			if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(base.rectTransform, screenPoint, eventCamera, out var localPoint))
			{
				return false;
			}
			bool inside = false;
			int num = points.Length - 1;
			for (int i = 0; i < points.Length; i++)
			{
				Vector2 vector = points[i];
				Vector2 vector2 = points[num];
				if (((vector.y > localPoint.y) != (vector2.y > localPoint.y)) && localPoint.x < (vector2.x - vector.x) * (localPoint.y - vector.y) / (vector2.y - vector.y) + vector.x)
				{
					inside = !inside;
				}
				num = i;
			}
			return inside;
		}
	}
}
