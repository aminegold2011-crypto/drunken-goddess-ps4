using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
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

			public Vector2 CloseTime = (Vector2)1036831949;

			public Vector2 RestTime;

			public float FlutterChance;

			public static readonly Shape Anal;

			public static readonly Shape Pussy;

			public Shape()
			{
				//IL_000b: Expected VT, but got I4
				//IL_001c: Expected VT, but got I4
				_ = 1043878380;
				RestTime = (Vector2)1048576000;
				_ = 1070386381;
				FlutterChance = 0.25f;
			}

			static Shape()
			{
				//IL_00f9: Expected VT, but got I4
				//IL_010d: Expected VT, but got I4
				//IL_0130: Expected VT, but got I4
				//IL_0144: Expected VT, but got I4
				//IL_0158: Expected VT, but got I4
				//IL_001c: Expected VT, but got I4
				//IL_0030: Expected VT, but got I4
				//IL_0058: Expected VT, but got I4
				//IL_006c: Expected VT, but got I4
				//IL_0080: Expected VT, but got I4
				//IL_00b0: Expected VT, but got I4
				//IL_00c4: Expected VT, but got I4
				Shape shape = new Shape
				{
					CloseTime = (Vector2)1036831949
				};
				_ = 1043878380;
				shape.RestTime = (Vector2)1048576000;
				_ = 1070386381;
				shape.FlutterChance = 0.25f;
				shape.Centre = (Vector2)1127612416;
				_ = 1125515264;
				shape.FullReach = (Vector2)1105199104;
				_ = 1108344832;
				shape.ZeroReach = (Vector2)1118830592;
				_ = 1119748096;
				shape.Open = 0.16f;
				shape.Squeeze = 0.05f;
				Anal = shape;
				Shape shape2 = new Shape
				{
					CloseTime = (Vector2)1036831949
				};
				_ = 1043878380;
				shape2.RestTime = (Vector2)1048576000;
				_ = 1070386381;
				shape2.FlutterChance = 0.25f;
				shape2.Centre = (Vector2)1127874560;
				_ = 1123680256;
				shape2.FullReach = (Vector2)1104150528;
				_ = 1112014848;
				shape2.ZeroReach = (Vector2)1117782016;
				_ = 1119354880;
				shape2.Open = 0.07f;
				shape2.Squeeze = 0.03f;
				shape2.CloseTime = (Vector2)1047904911;
				_ = 1052938076;
				shape2.RestTime = (Vector2)1058642330;
				_ = 1077936128;
				shape2.FlutterChance = 0.5f;
				Pussy = shape2;
			}
		}

		private enum Phase
		{
			Rest = 0,
			Opening = 1,
			Hold = 2,
			Closing = 3,
			Squeeze = 4,
			Flutter = 5
		}

		private const float PicW = 378f;

		private const float PicH = 295f;

		private Shape _shape = Shape.Anal;

		private static readonly Vector2 OpenTime;

		private static readonly Vector2 HoldTime;

		private const float SqueezeTime = 0.22f;

		private static readonly Vector2 Strength;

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
					Graphic graphic2 = base.graphic;
					graphic2.SetVerticesDirty();
				}
			}
		}

		protected override void OnEnable()
		{
			base.OnEnable();
			_phase = Phase.Rest;
			float len = UnityEngine.Random.Range(0.2f, 0.6f);
			_len = len;
			_value = 0f;
		}

		private void Update()
		{
			float unscaledDeltaTime = Time.unscaledDeltaTime;
			Step(unscaledDeltaTime);
			Graphic graphic = base.graphic;
			if (graphic != null)
			{
				Graphic graphic2 = base.graphic;
				graphic2.SetVerticesDirty();
			}
		}

		private void Step(float dt)
		{
			//IL_0141: Expected Obj, but got I8
			//IL_008f: Expected F4, but got I4
			//IL_007c: Expected Obj, but got I8
			//IL_00e2: Expected Obj, but got I8
			while (true)
			{
				float num = (_t = dt + _t);
				float num2;
				if (_len > 0f)
				{
					num2 = num / _len;
					if (0f > num2)
					{
						goto IL_0086;
					}
					if (!(num2 > 1f))
					{
						goto IL_012a;
					}
				}
				num2 = 1f;
				goto IL_012a;
				IL_012a:
				Phase phase = _phase;
				object obj = 6442450944L;
				if (_phase <= Phase.Flutter)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rsi_v1+4E9A38+v107 @ rax_v2 (WRMY.Lobby.AnalPulse+Phase)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v124 @ rcx_v5 (should have been resolved before IL gen)");
					goto IL_0086;
				}
				if (!(_len > num))
				{
					Phase phase2 = _phase;
					_t = 0f;
					if (_phase <= Phase.Flutter)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rsi_v1+4E9A50+v147 @ rax_v4 (WRMY.Lobby.AnalPulse+Phase)*4]");
						object obj3 = 0 + 6442450944L;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v150 @ rcx_v3 (should have been resolved before IL gen)");
						continue;
					}
					break;
				}
				break;
				IL_0086:
				num2 = 0f;
				goto IL_012a;
			}
		}

		public unsafe override void ModifyMesh(VertexHelper vh)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_00c1: Expected Obj, but got I4
			//IL_01a1: Unknown result type (might be due to invalid IL or missing references)
			//IL_01a6: Expected Obj, but got Unknown
			//IL_01b8: Expected Obj, but got I4
			//IL_0a6b: Expected Obj, but got I4
			//IL_0a74: Expected Obj, but got I4
			//IL_01fe: Expected F4, but got I4
			//IL_04c5: Unknown result type (might be due to invalid IL or missing references)
			//IL_04ca: Expected Obj, but got Unknown
			//IL_0244: Expected F4, but got I4
			//IL_0523: Expected Obj, but got I
			//IL_028a: Expected F4, but got I4
			//IL_02d0: Expected F4, but got I4
			//IL_05ce: Unknown result type (might be due to invalid IL or missing references)
			//IL_05d3: Expected Obj, but got Unknown
			//IL_05e3: Unknown result type (might be due to invalid IL or missing references)
			//IL_05e8: Expected Obj, but got Unknown
			//IL_0641: Expected Obj, but got I
			//IL_067c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0681: Expected Obj, but got Unknown
			//IL_0316: Expected F4, but got I4
			//IL_06da: Expected Obj, but got I
			//IL_06f7: Expected Obj, but got I
			//IL_0714: Expected Obj, but got I
			//IL_0731: Expected Obj, but got I
			//IL_035c: Expected F4, but got I4
			//IL_08fe: Expected VT, but got Ref
			//IL_097c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0981: Expected Obj, but got Unknown
			//IL_03fa: Unknown result type (might be due to invalid IL or missing references)
			//IL_03ff: Expected Obj, but got Unknown
			//IL_0408: Unknown result type (might be due to invalid IL or missing references)
			//IL_040d: Expected Obj, but got Unknown
			//IL_0af5: Expected Obj, but got I4
			//IL_0466: Expected Obj, but got I4
			object obj2 = default;
			object obj = (object)(&obj2);
			if (!base.IsActive())
			{
				return;
			}
			int currentVertCount = vh.currentVertCount;
			if (currentVertCount != 4)
			{
				return;
			}
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			obj = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			_ = 0;
			UIVertex vertex = default;
			vh.PopulateUIVertex(ref vertex, 0);
			vh.PopulateUIVertex(ref System.Runtime.CompilerServices.Unsafe.As<object, UIVertex>(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 160)), 1);
			vh.PopulateUIVertex(ref System.Runtime.CompilerServices.Unsafe.As<object, UIVertex>(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 64)), 2);
			vh.PopulateUIVertex(ref System.Runtime.CompilerServices.Unsafe.As<object, UIVertex>(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 48)), 3);
			Shape shape = _shape;
			float num = shape.Open * _value;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-3C]");
			object obj4 = default;
			object obj3 = 0 - obj4;
			vh.Clear();
			object obj5 = 0;
			Vector2 vector = default;
			bool flag6;
			do
			{
				float num2 = (float)obj5 / 28f;
				bool flag = 0f < num2;
				float num3 = 0f - num2;
				bool flag2 = num3 == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				object obj6 = flag4 & flag3;
				object obj7 = 0;
				do
				{
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-70]");
					_ = 0;
					float num4 = (float)obj7 / 36f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-60]");
					_ = 0;
					_ = 0;
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-80]");
					_ = 0;
					float num5;
					if (0f > num4)
					{
						num5 = 0f;
					}
					else
					{
						num5 = ((num4 > 1f) ? 1f : num4);
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+38]");
					object obj8 = 0 - vector;
					float num6 = (float)obj8 * num5;
					float num7 = num6 + (float)vector;
					float num8;
					if (0f > num4)
					{
						num8 = 0f;
					}
					else
					{
						num8 = ((num4 > 1f) ? 1f : num4);
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-38]");
					nint num9 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+A8]");
					object obj9 = num9 - 0;
					float num10 = (float)obj9 * num8;
					float num11 = num10;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+A8]");
					float num12 = num11 + 0f;
					float num13;
					if (obj6 != null)
					{
						num13 = 0f;
					}
					else
					{
						num13 = ((num2 > 1f) ? 1f : num2);
					}
					float num14 = num12 - num7;
					float num15 = num14 * num13;
					float num16 = num15 + num7;
					float num17;
					if (0f > num4)
					{
						num17 = 0f;
					}
					else
					{
						num17 = ((num4 > 1f) ? 1f : num4);
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+64]");
					object obj10 = 0 - vector;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+5C]");
					object obj11 = 0 - vector;
					float num18 = (float)obj10 * num17;
					float num19 = (float)obj11 * num17;
					float num20 = num18 + (float)vector;
					float num21 = num19 + (float)vector;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+60]");
					nint num22 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-80]");
					object obj12 = num22 - 0;
					float num23 = (float)obj12 * num17;
					float num24 = num23;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-80]");
					float num25 = num24 + 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+68]");
					object obj13 = 0 - vector;
					float num26 = (float)obj13 * num17;
					float num27 = num26 + (float)vector;
					float num28;
					if (0f > num4)
					{
						num28 = 0f;
					}
					else
					{
						num28 = ((num4 > 1f) ? 1f : num4);
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-14]");
					nint num29 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+CC]");
					object obj14 = num29 - 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-10]");
					nint num30 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+D0]");
					object obj15 = num30 - 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-C]");
					nint num31 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+D4]");
					object obj16 = num31 - 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-8]");
					nint num32 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+D8]");
					object obj17 = num32 - 0;
					float num33 = (float)obj14 * num28;
					float num34 = (float)obj15 * num28;
					float num35 = num33;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+CC]");
					float num36 = num35 + 0f;
					float num37 = (float)obj16 * num28;
					float num38 = num34;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+D0]");
					float num39 = num38 + 0f;
					float num40 = (float)obj17 * num28;
					float num41 = num37;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+D4]");
					float num42 = num41 + 0f;
					float num43 = num40;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+D8]");
					float num44 = num43 + 0f;
					float num45;
					if (obj6 != null)
					{
						num45 = 0f;
					}
					else
					{
						num45 = ((num2 > 1f) ? 1f : num2);
					}
					float num46 = num42;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+318]");
					float num47 = num46 - 0f;
					float num48 = num44 - num27;
					float num49 = num36 - num21;
					float num50 = num39 - num25;
					float num51 = num47 * num45;
					float num52 = num49 * num45;
					float num53 = num51;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+318]");
					float num54 = num53 + 0f;
					float num55 = num50 * num45;
					float num56 = num48 * num45;
					float num57 = num52 + num21;
					float num58 = num55 + num25;
					float num59 = num56 + num27;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+300]");
					bool flag5 = (nint)0 == 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001804E9431h\"");
					if (!flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-40]");
						if ((nint)0 > (nint)0 && (nint)obj3 > 0)
						{
							float num60 = Weight(vector, _shape);
							if (!(num60 > 0f))
							{
							}
						}
					}
					UIVertex v = (UIVertex)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 432));
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+110]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+130]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-48]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+180]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+140]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+190]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1-50]");
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+1A0]");
					_ = 0;
					vh.AddVert(v);
					obj7++;
				}
				while ((nint)obj7 <= 36);
				obj5++;
				object obj18 = obj5 - 28;
				flag6 = obj18 == null;
			}
			while ((nint)obj5 <= 28);
			int num61 = 38;
			do
			{
				int num62 = num61;
				object obj19;
				do
				{
					int idx = num62 - 1;
					int idx2 = num62 - 38;
					vh.AddTriangle(idx2, idx, num62);
					int idx3 = num62 - 37;
					int idx4 = num62 - 38;
					vh.AddTriangle(idx4, num62, idx3);
					num62++;
					obj19 = !flag6;
				}
				while (obj19 != null);
				num61 += 37;
				object obj20 = num61 - 1074;
				flag6 = obj20 == null;
			}
			while (num61 < 1074);
		}

		private static float Weight(Vector2 d, Shape s)
		{
			//IL_001a: Unknown result type (might be due to invalid IL or missing references)
			//IL_001f: Expected Obj, but got Unknown
			//IL_0031: Expected Obj, but got VT
			//IL_01e5: Expected Obj, but got VT
			//IL_01f5: Unknown result type (might be due to invalid IL or missing references)
			//IL_01fa: Expected Obj, but got Unknown
			//IL_0088: Expected Obj, but got I4
			//IL_00dc: Invalid comparison between Obj and F4
			//IL_00b7: Expected Obj, but got I4
			//IL_01d3: Expected F4, but got I4
			//IL_00fc: Invalid comparison between F4 and Obj
			//IL_01c8: Expected F4, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [s @ rdx (WRMY.Lobby.AnalPulse+Shape)+1C]");
			object obj2 = default;
			object obj = obj2 / 0;
			object obj3 = d / s.FullReach;
			object obj4 = obj * obj;
			object obj5 = obj3 * obj3;
			object obj6 = obj4 + obj5;
			object obj7;
			if (0 <= (nint)obj6)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtss xmm7,xmm1\"");
				obj7 = 0;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B36D8");
				obj7 = obj6;
			}
			object obj8 = d / s.ZeroReach;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [s @ rdx (WRMY.Lobby.AnalPulse+Shape)+24]");
			object obj9 = obj2 / 0;
			object obj10 = obj8 * obj8;
			object obj11 = obj9 * obj9;
			object obj12 = obj11 + obj10;
			object obj13;
			if (0 <= (nint)obj12)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtss xmm0,xmm6\"");
				obj13 = 0;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B36D8");
				obj13 = obj12;
			}
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj13) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)1f))
			{
				bool flag = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)1f) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj7);
				float result = 1f;
				if (!flag)
				{
					float num = 1f - (float)obj13;
					float num2 = (float)obj7 - 1f;
					float num3 = (float)obj7 - 1f;
					float num4 = num + num2;
					bool flag2 = !(0.0001f < num4);
					float num5 = 0.0001f;
					if (!flag2)
					{
						num5 = num4;
					}
					float num6 = num3 / num5;
					if (!(0f > num6))
					{
						if (num6 > 1f)
						{
							num6 = 1f;
						}
					}
					else
					{
						num6 = 0f;
					}
					float num7 = num6 + num6;
					float num8 = num6 * num6;
					float num9 = 3f - num7;
					float num10 = num9 * num8;
					result = 1f - num10;
				}
				return result;
			}
			return 0f;
		}

		private static float Sq(float v)
		{
			return v * v;
		}

		static AnalPulse()
		{
			//IL_0013: Expected I, but got Obj
			//IL_002d: Expected VT, but got I4
			//IL_0041: Expected I, but got Obj
			//IL_005b: Expected VT, but got I4
			//IL_006f: Expected I, but got Obj
			//IL_0089: Expected VT, but got I4
			nint num = (nint)typeof(AnalPulse);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v24 @ rax_v2 (Il2CppClass<WRMY.Lobby.AnalPulse>)+B8]");
			nint num2 = 0;
			OpenTime = (Vector2)1057803469;
			_ = 1066611507;
			nint num3 = (nint)typeof(AnalPulse);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v26 @ rax_v3 (Il2CppClass<WRMY.Lobby.AnalPulse>)+B8]");
			nint num4 = 0;
			HoldTime = (Vector2)0;
			_ = 1048576000;
			nint num5 = (nint)typeof(AnalPulse);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v28 @ rax_v4 (Il2CppClass<WRMY.Lobby.AnalPulse>)+B8]");
			nint num6 = 0;
			Strength = (Vector2)1057803469;
			_ = 1065353216;
		}
	}
}
