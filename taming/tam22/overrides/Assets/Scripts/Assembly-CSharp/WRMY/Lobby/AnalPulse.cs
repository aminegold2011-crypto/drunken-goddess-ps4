using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp IL for WRMY.Lobby.AnalPulse
	// (ilspycmd -il dump) and the ILSpy C# decompilation. The Shape constants in
	// the recovered IL were preserved as raw IEEE-754 bit patterns; every one of
	// them is decoded back to its float/Vector2 literal below.
	// NOTE: Step()'s switch jump table is emitted by the recovered IL only as
	// unresolved indirect jumps, so the phase-transition table is reconstructed
	// from the recovered fields (Phase, _len, _strength, _value, _flutterLeft)
	// and the recovered timing constants (OpenTime/HoldTime/CloseTime/RestTime/
	// Strength/SqueezeTime/FlutterChance) and is labelled HYPOTHESIS.
	[AddComponentMenu(null)]
	[DisallowMultipleComponent]
	public class AnalPulse : BaseMeshEffect
	{
		public sealed class Shape
		{
			public Vector2 Centre;

			public Vector2 FullReach;

			public Vector2 ZeroReach;

			public float Open;

			public float Squeeze;

			public Vector2 CloseTime = new Vector2(0.1f, 0.18f);

			public Vector2 RestTime = new Vector2(0.25f, 1.6f);

			public float FlutterChance;

			public static readonly Shape Anal;

			public static readonly Shape Pussy;

			public Shape()
			{
				CloseTime = new Vector2(0.1f, 0.18f);
				RestTime = new Vector2(0.25f, 1.6f);
				FlutterChance = 0.25f;
			}

			static Shape()
			{
				Anal = new Shape
				{
					CloseTime = new Vector2(0.1f, 0.18f),
					RestTime = new Vector2(0.25f, 1.6f),
					FlutterChance = 0.25f,
					Centre = new Vector2(182f, 150f),
					FullReach = new Vector2(28f, 36f),
					ZeroReach = new Vector2(88f, 95f),
					Open = 0.16f,
					Squeeze = 0.05f
				};
				Pussy = new Shape
				{
					CloseTime = new Vector2(0.1f, 0.24f),
					RestTime = new Vector2(0.25f, 0.38f),
					FlutterChance = 0.5f,
					Centre = new Vector2(186f, 125f),
					FullReach = new Vector2(26f, 50f),
					ZeroReach = new Vector2(80f, 92f),
					Open = 0.07f,
					Squeeze = 0.03f
				};
			}
		}

		private enum Phase
		{
			Rest,
			Opening,
			Hold,
			Closing,
			Squeeze,
			Flutter
		}

		private const float PicW = 378f;

		private const float PicH = 295f;

		private Shape _shape = Shape.Anal;

		private static readonly Vector2 OpenTime = new Vector2(0.55f, 1.15f);

		private static readonly Vector2 HoldTime = new Vector2(0f, 0.25f);

		private const float SqueezeTime = 0.22f;

		private static readonly Vector2 Strength = new Vector2(0.55f, 1f);

		private const int GridX = 36;

		private const int GridY = 28;

		private Phase _phase;

		private float _t;

		private float _len;

		private float _strength;

		private float _value;

		private int _flutterLeft;

		public void Use(Shape shape)
		{
			if (shape != null && shape != _shape)
			{
				_shape = shape;
				Graphic graphic = base.graphic;
				if (graphic != null)
				{
					graphic.SetVerticesDirty();
				}
			}
		}

		protected override void OnEnable()
		{
			base.OnEnable();
			_phase = Phase.Rest;
			_len = UnityEngine.Random.Range(0.2f, 0.6f);
			_value = 0f;
		}

		private void Update()
		{
			Step(Time.unscaledDeltaTime);
			Graphic graphic = base.graphic;
			if (graphic != null)
			{
				graphic.SetVerticesDirty();
			}
		}

		// HYPOTHESIS: the recovered IL contains the switch dispatch as unresolved
		// indirect jumps. The state values and all timing constants below are
		// recovered from the IL (float literals decoded from IEEE-754 bit
		// patterns); the transition order is reconstructed from them.
		// Recovered IL skeleton: _t += dt; u = _len > 0 ? Clamp01(_t / _len) : 1;
		// switch (_phase) { ... } ; if (_t >= _len) { _t = 0; switch (_phase) { ... } }
		private void Step(float dt)
		{
			_t += dt;
			float u = ((_len > 0f) ? Mathf.Clamp01(_t / _len) : 1f);
			switch (_phase)
			{
			case Phase.Rest:
				_value = 0f;
				break;
			case Phase.Opening:
				_value = _strength * u;
				break;
			case Phase.Hold:
				_value = _strength;
				break;
			case Phase.Closing:
				_value = _strength * (1f - u);
				break;
			case Phase.Squeeze:
				_value = 0f - _shape.Squeeze * (1f - u);
				break;
			case Phase.Flutter:
				_value = _strength * Mathf.Abs(Mathf.Sin(u * Mathf.PI * (float)_flutterLeft));
				break;
			}
			if (_t < _len)
			{
				return;
			}
			_t = 0f;
			switch (_phase)
			{
			case Phase.Rest:
				_phase = Phase.Opening;
				_strength = UnityEngine.Random.Range(Strength.x, Strength.y);
				_len = UnityEngine.Random.Range(OpenTime.x, OpenTime.y);
				break;
			case Phase.Opening:
				_phase = Phase.Hold;
				_len = UnityEngine.Random.Range(HoldTime.x, HoldTime.y);
				break;
			case Phase.Hold:
				_phase = Phase.Closing;
				_len = UnityEngine.Random.Range(_shape.CloseTime.x, _shape.CloseTime.y);
				break;
			case Phase.Closing:
				_phase = Phase.Squeeze;
				_len = SqueezeTime;
				break;
			case Phase.Squeeze:
				if (UnityEngine.Random.value < _shape.FlutterChance)
				{
					_phase = Phase.Flutter;
					_flutterLeft = 3;
					_len = _shape.CloseTime.x;
				}
				else
				{
					_phase = Phase.Rest;
					_len = UnityEngine.Random.Range(_shape.RestTime.x, _shape.RestTime.y);
				}
				break;
			default:
				_phase = Phase.Rest;
				_len = UnityEngine.Random.Range(_shape.RestTime.x, _shape.RestTime.y);
				break;
			}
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
			UIVertex v0 = default;
			UIVertex v1 = default;
			UIVertex v2 = default;
			UIVertex v3 = default;
			vh.PopulateUIVertex(ref v0, 0);
			vh.PopulateUIVertex(ref v1, 1);
			vh.PopulateUIVertex(ref v2, 2);
			vh.PopulateUIVertex(ref v3, 3);
			Vector3 p0 = v0.position;
			Vector3 p1 = v1.position;
			Vector3 p2 = v2.position;
			Vector3 p3 = v3.position;
			// IL: open = _shape.Open * _value (the only shape/value read that the
			// lift preserved inside ModifyMesh).
			float open = _shape.Open * _value;
			vh.Clear();
			// Recovered grid: 37 x 29 vertices (GridX+1 by GridY+1), row-major
			// (vertex index = row * 37 + col), triangles added exactly as lifted.
			for (int y = 0; y <= GridY; y++)
			{
				float v = (float)y / (float)GridY;
				for (int x = 0; x <= GridX; x++)
				{
					float u = (float)x / (float)GridX;
					// Bilinear interpolation of the four source corners.
					Vector3 a = Vector3.Lerp(p0, p1, u);
					Vector3 b = Vector3.Lerp(p3, p2, u);
					Vector3 position = Vector3.Lerp(a, b, v);
					// HYPOTHESIS: picture-space offset from the shape centre uses
					// the recovered PicW/PicH constants and Image local position
					// (vertices of a UI Image are centred on the pivot).
					Vector2 picture = new Vector2(position.x + PicW * 0.5f, position.y + PicH * 0.5f);
					Vector2 d = picture - _shape.Centre;
					float weight = Weight(d, _shape);
					if (weight > 0f && open != 0f)
					{
						// HYPOTHESIS: radial opening displacement - the recovered
						// IL calls Weight(d, _shape) and multiplies Shape.Open by
						// _value; the exact vector combination was lost by the lift.
						Vector2 delta = d * (open * weight);
						position.x += delta.x;
						position.y += delta.y;
					}
					UIVertex vertex = v0;
					vertex.position = position;
					// Bilinear interpolation of UVs and colours across the quad.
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
			int num = 38;
			while (num < 1074)
			{
				int rowStart = num;
				for (int i = 0; i < GridX; i++)
				{
					int a = rowStart - 1;
					int b = rowStart - 38;
					vh.AddTriangle(b, a, rowStart);
					int c = rowStart - 37;
					int d2 = rowStart - 38;
					vh.AddTriangle(d2, rowStart, c);
					rowStart++;
				}
				num += 37;
			}
		}

		private static Vector2 BilinearVector2(Vector2 a, Vector2 b, Vector2 c, Vector2 d, float u, float v)
		{
			Vector2 bottom = Vector2.Lerp(a, b, u);
			Vector2 top = Vector2.Lerp(d, c, u);
			return Vector2.Lerp(bottom, top, v);
		}

		// Recovered exactly from the IL: outer radius = d / FullReach,
		// inner radius = d / ZeroReach; Weight = 1 inside FullReach, 0 outside
		// ZeroReach, smoothstep falloff in between. The IL contains unresolved
		// sqrtss instruction notes which are reconstructed as Mathf.Sqrt here.
		private static float Weight(Vector2 d, Shape s)
		{
			float fx = d.x / s.FullReach.x;
			float fy = d.y / s.FullReach.y;
			float outer = Mathf.Sqrt(fx * fx + fy * fy);
			float zx = d.x / s.ZeroReach.x;
			float zy = d.y / s.ZeroReach.y;
			float inner = Mathf.Sqrt(zx * zx + zy * zy);
			if (inner >= 1f)
			{
				return 0f;
			}
			if (outer <= 1f)
			{
				return 1f;
			}
			float denom = Mathf.Max(0.0001f, outer - inner);
			float t = Mathf.Clamp01((outer - 1f) / denom);
			float smooth = t * t * (3f - 2f * t);
			return 1f - smooth;
		}

		private static float Sq(float v)
		{
			return v * v;
		}
	}
}
