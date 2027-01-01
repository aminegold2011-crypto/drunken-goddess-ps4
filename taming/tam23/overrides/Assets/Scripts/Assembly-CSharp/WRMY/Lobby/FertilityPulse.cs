using System;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp IL for WRMY.Lobby.FertilityPulse
	// (ilspycmd -il -t WRMY.Lobby.FertilityPulse) and the fresh ILSpy 11 decompile.
	// The native lifted IL lost the scalar xmm algebra for the Vector2 helpers and the
	// grid-displacement math; the affected sites are labelled HYPOTHESIS below.
	[AddComponentMenu(null)]
	[DisallowMultipleComponent]
	public class FertilityPulse : BaseMeshEffect
	{
		private const float PicW = 323f;

		private const float PicH = 321f;

		// Decoded from the static constructor IL bit patterns:
		// 0x43210000 = 161f, 0x42B40000 = 90f.
		private static readonly Vector2 Centre = new Vector2(161f, 90f);

		// 0x42700000 = 60f.
		private static readonly Vector2 FullReach = new Vector2(60f, 60f);

		// 0x42C80000 = 100f, 0x42BE0000 = 95f.
		private static readonly Vector2 ZeroReach = new Vector2(100f, 95f);

		public const float Period = 1.7142857f;

		public const float Swell = 0.03f;

		public const float SecondBeat = 0.55f;

		private const float SecondAt = 0.45771426f;

		private const float BeatLength = 0.324f;

		private const int Grid = 24;

		private void Update()
		{
			Graphic graphic = base.graphic;
			if (graphic != null)
			{
				Graphic graphic2 = base.graphic;
				if (graphic2.isActiveAndEnabled)
				{
					Graphic graphic3 = base.graphic;
					graphic3.SetVerticesDirty();
				}
			}
		}

		public static float Pulse(float time)
		{
			// Recovered IL: floor(time / Period) * Period subtracted from time, clamped
			// to [0, Period], then the primary beat plus the delayed second beat at 55%.
			float cycle = Mathf.Floor(time / Period);
			float local = time - cycle * Period;
			if (local < 0f)
			{
				local = 0f;
			}
			else if (local > Period)
			{
				local = Period;
			}
			float first = Beat(local);
			float second = Beat(local - SecondAt) * SecondBeat;
			return first + second;
		}

		private static float Beat(float t)
		{
			// Recovered IL condition: 0 < t < BeatLength. The lost native call between
			// the angle division and the squaring is Mathf.Sin (the sibling mesh effect
			// AnalPulse uses the same sin-squared pulse shape).
			if (!(0f < t) || !(t < BeatLength))
			{
				return 0f;
			}
			float angle = t * (float)Math.PI;
			float s = Mathf.Sin(angle / BeatLength);
			return s * s;
		}

		public override void ModifyMesh(VertexHelper vh)
		{
			if (!IsActive())
			{
				return;
			}
			int currentVertCount = vh.currentVertCount;
			if (currentVertCount != 4)
			{
				return;
			}
			UIVertex v0 = default(UIVertex);
			UIVertex v1 = default(UIVertex);
			UIVertex v2 = default(UIVertex);
			UIVertex v3 = default(UIVertex);
			vh.PopulateUIVertex(ref v0, 0);
			vh.PopulateUIVertex(ref v1, 1);
			vh.PopulateUIVertex(ref v2, 2);
			vh.PopulateUIVertex(ref v3, 3);
			Vector3 p0 = v0.position;
			Vector3 p1 = v1.position;
			Vector3 p2 = v2.position;
			Vector3 p3 = v3.position;
			// Recovered IL: swell = Pulse(Time.unscaledTime) * 0.03f.
			float swell = Pulse(Time.unscaledTime) * 0.03f;
			vh.Clear();
			// Recovered grid: 25 x 25 vertices (Grid+1 by Grid+1), row-major
			// (vertex index = row * 25 + col). The IL bounds are 0..24 on both axes.
			for (int y = 0; y <= Grid; y++)
			{
				float v = (float)y / (float)Grid;
				for (int x = 0; x <= Grid; x++)
				{
					float u = (float)x / (float)Grid;
					// HYPOTHESIS: bilinear interpolation of the four source quad corners
					// (the lifted scalar lerp arithmetic is consistent with this order).
					Vector3 a = Vector3.Lerp(p0, p1, u);
					Vector3 b = Vector3.Lerp(p3, p2, u);
					Vector3 position = Vector3.Lerp(a, b, v);
					// HYPOTHESIS: picture-space offset from the recovered Centre using
					// the recovered PicW/PicH and Image local position (same convention
					// as the sibling accepted AnalPulse reconstruction).
					Vector2 picture = new Vector2(position.x + PicW * 0.5f, position.y + PicH * 0.5f);
					Vector2 d = picture - Centre;
					float weight = Weight(d);
					if (weight > 0f && swell != 0f)
					{
						// HYPOTHESIS: radial swell of 3% scaled by Weight(d); the lifted
						// IL keeps the Weight(d) call, the 0.03f factor and the >0 guard,
						// but the vector multiply itself was lost in native xmm math.
						Vector2 delta = d * (swell * weight);
						position.x += delta.x;
						position.y += delta.y;
					}
					UIVertex vertex = v0;
					vertex.position = position;
					// HYPOTHESIS: the lifted attribute copies match bilinear UV0 and
					// colour interpolation across the quad (same as AnalPulse).
					vertex.uv0 = BilinearVector2(v0.uv0, v1.uv0, v2.uv0, v3.uv0, u, v);
					Color32 c0 = v0.color;
					Color32 c1 = v1.color;
					Color32 c2 = v2.color;
					Color32 c3 = v3.color;
					Color32 bottom = Color32.Lerp(c0, c1, u);
					Color32 top = Color32.Lerp(c3, c2, u);
					vertex.color = Color32.Lerp(bottom, top, v);
					vh.AddVert(vertex);
				}
			}
			// Recovered IL: rowStart starts at 26 and advances by 25 while < 626;
			// 24 quads per row, two triangles each.
			int rowStart = 26;
			while (rowStart < 626)
			{
				int cursor = rowStart;
				for (int i = 0; i < Grid; i++)
				{
					vh.AddTriangle(cursor - 26, cursor - 1, cursor);
					vh.AddTriangle(cursor - 26, cursor, cursor - 25);
					cursor++;
				}
				rowStart += 25;
			}
		}

		private static Vector2 BilinearVector2(Vector2 a, Vector2 b, Vector2 c, Vector2 d, float u, float v)
		{
			Vector2 bottom = Vector2.Lerp(a, b, u);
			Vector2 top = Vector2.Lerp(d, c, u);
			return Vector2.Lerp(bottom, top, v);
		}

		// Recovered from the lifted IL: full = |d / FullReach|, zero = |d / ZeroReach|.
		// Returns 0 when zero >= 1, 1 when full <= 1, otherwise 1 - smoothstep(t)
		// with t = clamp01((full - 1) / max(0.0001, (1 - zero) + (full - 1))).
		private static float Weight(Vector2 d)
		{
			float fx = d.x / FullReach.x;
			float fy = d.y / FullReach.y;
			float full = Mathf.Sqrt(fx * fx + fy * fy);
			float zx = d.x / ZeroReach.x;
			float zy = d.y / ZeroReach.y;
			float zero = Mathf.Sqrt(zx * zx + zy * zy);
			if (!(zero < 1f))
			{
				return 0f;
			}
			if (full <= 1f)
			{
				return 1f;
			}
			float span = full - 1f;
			float denom = Mathf.Max(0.0001f, (1f - zero) + span);
			float t = span / denom;
			if (t < 0f)
			{
				t = 0f;
			}
			else if (t > 1f)
			{
				t = 1f;
			}
			float smooth = (3f - (t + t)) * (t * t);
			return 1f - smooth;
		}

		private static float Sq(float v)
		{
			return v * v;
		}
	}
}
