using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	[RequireComponent(typeof(Image))]
	public class MazePath : MonoBehaviour
	{
		[Tooltip("Screw this path belongs to (0 = top-left, 1 = top-right, 2 = bottom-left, 3 = bottom-right)")]
		public int screwIndex;

		[Tooltip("Goal marker. Drag it in the Scene view to move the goal")]
		public RectTransform goal;

		[Tooltip("Pixels with alpha above this count as path (0-1)")]
		[Range(0.05f, 0.95f)]
		public float alphaThreshold = 0.5f;

		private float[] _dist;

		private int _texW;

		private int _texH;

		private bool _built;

		private bool _valid;

		private Image _image;

		private RectTransform _rt;

		public RectTransform Rect
		{
			get
			{
				if (_rt != null)
				{
					return _rt;
				}
				Transform transform = base.transform;
				bool flag = (object)transform == null;
				RectTransform rectTransform = null;
				if (!flag)
				{
					bool flag2 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform2 = null;
					if (!flag2)
					{
						transform2 = transform;
					}
					bool flag3 = (object)transform2 == null;
					rectTransform = (RectTransform)transform2;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						RectTransform result = default;
						return result;
					}
				}
				_rt = rectTransform;
				return rectTransform;
			}
		}

		public float LocalUnitsPerPixel
		{
			get
			{
				Build();
				if (_texW > 0)
				{
					RectTransform rect = Rect;
					return rect.rect.width / (float)_texW;
				}
				return 1f;
			}
		}

		public void Build()
		{
			//IL_017e: Expected Obj, but got I4
			//IL_0439: Expected Obj, but got I4
			//IL_018c: Expected Obj, but got I4
			//IL_0195: Expected Obj, but got I4
			//IL_0170: Expected Obj, but got I4
			//IL_04c7: Unknown result type (might be due to invalid IL or missing references)
			//IL_04cc: Expected Obj, but got Unknown
			//IL_04f6: Expected Obj, but got I4
			//IL_02ce: Unknown result type (might be due to invalid IL or missing references)
			//IL_02d3: Expected Obj, but got Unknown
			//IL_027e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0283: Expected Obj, but got Unknown
			//IL_0471: Expected F4, but got I4
			//IL_0291: Unknown result type (might be due to invalid IL or missing references)
			//IL_0296: Expected Obj, but got Unknown
			//IL_01c7: Expected Obj, but got I4
			//IL_01f3: Expected Obj, but got I4
			//IL_0226: Unknown result type (might be due to invalid IL or missing references)
			//IL_022b: Expected Obj, but got Unknown
			if (_built)
			{
				return;
			}
			_built = true;
			Image component = GetComponent<Image>();
			_image = component;
			Image image = _image;
			string message;
			if (image.sprite != null)
			{
				Texture2D texture = image.sprite.texture;
				if (texture.isReadable)
				{
					Rect textureRect = image.sprite.textureRect;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
					int texW = default;
					_texW = texW;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
					int texH = default;
					_texH = texH;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
					Color32[] pixels = texture.GetPixels32();
					float num = alphaThreshold * 255f;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
					object obj = default;
					object obj2;
					if ((nint)obj >= 1)
					{
						bool flag = (nint)obj <= 254;
						obj2 = obj;
						if (!flag)
						{
							obj2 = 254;
						}
					}
					else
					{
						obj2 = 1;
					}
					object obj3 = _texH * _texW;
					double[] array = new double[obj3];
					if (_texH > 0)
					{
						object obj4 = 0;
						object obj5 = 0;
						object obj7 = default;
						object obj10 = default;
						do
						{
							int width = texture.width;
							object obj6 = obj5 + obj7;
							object obj8 = width * obj6;
							object obj9 = obj8 + obj10;
							bool flag2 = _texW <= 0;
							object obj11 = 0;
							if (!flag2)
							{
								do
								{
									if (obj11 != null && obj5 != null)
									{
										object obj12 = _texW - 1;
										if (obj11 != obj12)
										{
											object obj13 = _texH - 1;
											if (obj5 != obj13)
											{
												object obj14 = obj11 + obj9;
												obj4 = obj5 * _texW;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v596 @ rax_v34 (UnityEngine.Color32[])+23+v828 @ rax_v54*4]");
												bool flag3 = 0 <= (nint)obj2;
												obj6 = obj14;
												if (flag3)
												{
													goto IL_0468;
												}
												num = 1E+20f;
												obj6 = obj14;
												goto IL_0476;
											}
										}
									}
									obj4 = obj5 * _texW;
									goto IL_0468;
									IL_0468:
									num = 0f;
									goto IL_0476;
									IL_0476:
									object obj15 = obj4 + obj11;
									obj11++;
									array[obj15] = num;
								}
								while ((nint)obj11 < _texW);
							}
							obj5++;
						}
						while ((nint)obj5 < _texH);
					}
					float[] dist = DistanceField(array, _texW, _texH);
					_dist = dist;
					_valid = true;
					return;
				}
				string text = name;
				string text2 = texture.name;
				message = "[LockerMiniGame] " + text + ": texture '" + text2 + "' is not readable. Enable Read/Write in its import settings.";
			}
			else
			{
				string text3 = name;
				message = "[LockerMiniGame] " + text3 + ": path sprite is missing.";
			}
			Debug.LogError(message, this);
		}

		public unsafe bool IsSafe(RectTransform board, Vector2 boardLocal, float radiusPx)
		{
			//IL_0234: Expected I4, but got Obj
			//IL_004f: Expected VT, but got Ref
			//IL_008d: Expected VT, but got Ref
			Build();
			if (_valid)
			{
				if ((object)board != null)
				{
					float num = default;
					Vector3 vector = board.TransformPoint((Vector3)(&num));
					RectTransform rect = Rect;
					if ((object)rect != null)
					{
						Vector3 vector2 = rect.InverseTransformPoint((Vector3)(&num));
						RectTransform rect2 = Rect;
						if ((object)rect2 != null)
						{
							Rect rect3 = rect2.rect;
							float num2 = vector2.x - rect3.xMin;
							object obj = default;
							float num3 = num2 / (float)obj;
							float num4 = num3 * (float)_texW;
							double num5 = Math.Floor(num4);
							object obj3 = default;
							object obj2 = obj3 - obj;
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2ss xmm0,dword ptr [rbx+44h]\"");
							object obj4 = obj2 / obj;
							double d = (double)obj4 * 0.0;
							double num6 = Math.Floor(d);
							if (num5 < 0.0 || num6 < 0.0 || !(num5 < (double)_texW) || !(num6 < (double)_texH))
							{
								return false;
							}
							float[] dist = _dist;
							if (_dist != null)
							{
								double num7 = num6 * (double)_texW;
								double num8 = num7 + num5;
								bool flag = dist[num8] < radiusPx;
								return !flag;
							}
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			return true;
		}

		public unsafe Vector2 GoalLocal(RectTransform board)
		{
			//IL_009f: Expected VT, but got Obj
			//IL_007b: Expected VT, but got Ref
			Vector2 result = default;
			if (goal != null)
			{
				if ((object)goal != null)
				{
					Vector3 position = goal.position;
					if ((object)board != null)
					{
						object obj = default;
						Vector3 vector = board.InverseTransformPoint((Vector3)(&obj));
						return result;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (Vector2)ex;
			}
			return result;
		}

		private static float[] DistanceField(double[] f, int w, int h)
		{
			//IL_0020: Expected Obj, but got I4
			//IL_03d5: Expected Obj, but got I4
			//IL_012a: Expected I4, but got Obj
			//IL_02ed: Expected I4, but got Obj
			//IL_05a0: Expected Obj, but got I4
			//IL_0316: Expected Obj, but got I4
			//IL_026e: Expected Obj, but got I4
			//IL_049c: Expected F8, but got I4
			//IL_0344: Expected Obj, but got I4
			bool flag = w > h;
			int num = w;
			if (!flag)
			{
				num = h;
			}
			double[] array = new double[num];
			double[] array2 = new double[num];
			int[] v = new int[num];
			object obj = num + 1;
			double[] array3 = new double[obj];
			bool flag2 = w <= 0;
			int num2 = h;
			int num3 = 0;
			if (flag2)
			{
				goto IL_01fb;
			}
			double[] z = default;
			while (true)
			{
				if (h > 0)
				{
					int num4 = num3;
					int num5 = 0;
					while (num4 < f.Length && num5 < array.Length)
					{
						int num6 = num4 + w;
						int num7 = num5 + 1;
						array[num5] = f[num4];
						bool flag3 = num7 < h;
						num4 = num6;
						num5 = num7;
						if (flag3)
						{
							continue;
						}
						goto IL_00f7;
					}
					break;
				}
				goto IL_00f7;
				IL_00f7:
				Edt1D(array, h, array2, v, z);
				bool flag4 = h <= 0;
				num2 = (int)array2;
				if (!flag4)
				{
					int num8 = num3;
					int num9 = 0;
					while (num9 < array2.Length && num8 < f.Length)
					{
						int num10 = num9 + 1;
						num2 = num8 + w;
						f[num8] = array2[num9];
						bool flag5 = num10 < h;
						num8 = num2;
						num9 = num10;
						if (flag5)
						{
							continue;
						}
						goto IL_01d0;
					}
					break;
				}
				goto IL_01d0;
				IL_01d0:
				num3++;
				if (num3 < w)
				{
					continue;
				}
				goto IL_01fb;
			}
			goto IL_0523;
			IL_01fb:
			if (h <= 0)
			{
				goto IL_03c8;
			}
			int num11 = 0;
			int num12 = 0;
			while (true)
			{
				if (w > 0)
				{
					int num13 = 0;
					while (true)
					{
						object obj2 = num13 + num12;
						if ((nint)obj2 >= f.Length || num13 >= array.Length)
						{
							break;
						}
						object obj3 = num13 + num12;
						int num14 = num13 + 1;
						array[num13] = f[obj3];
						bool flag6 = num14 < w;
						num13 = num14;
						if (flag6)
						{
							continue;
						}
						goto IL_02ba;
					}
					break;
				}
				goto IL_02ba;
				IL_02ba:
				Edt1D(array, w, array2, v, z);
				bool flag7 = w <= 0;
				num2 = (int)array2;
				if (!flag7)
				{
					int num15 = 0;
					while (num15 < array2.Length)
					{
						object obj4 = num15 + num12;
						if ((nint)obj4 >= f.Length)
						{
							break;
						}
						object obj5 = num15 + num12;
						num2 = num15 + 1;
						f[obj5] = array2[num15];
						bool flag8 = num2 < w;
						num15 = num2;
						if (flag8)
						{
							continue;
						}
						goto IL_0390;
					}
					break;
				}
				goto IL_0390;
				IL_0390:
				num11++;
				num12 += w;
				if (num11 < h)
				{
					continue;
				}
				goto IL_03c8;
			}
			goto IL_0523;
			IL_03c8:
			object obj6 = w * h;
			float[] array4 = new float[obj6];
			int num16 = 0;
			int num17 = 0;
			while (true)
			{
				if (num17 < array4.Length)
				{
					if (num16 >= f.Length || num16 >= array4.Length)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,xmm6\"");
					double num18;
					if (num16 <= array4.Length)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtpd xmm0,xmm6\"");
						num18 = 0.0;
					}
					else
					{
						num18 = Math.Sqrt(f[num16]);
					}
					int num19 = num16 + 1;
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsd2ss xmm0,xmm0\"");
					array4[num16] = (float)num18;
					num16 = num19;
					num17 = num19;
					continue;
				}
				return array4;
			}
			goto IL_0523;
			IL_0523:
			return (float[])(object)new IndexOutOfRangeException();
		}

		private static double Intersect(double[] f, int q, int p)
		{
			//IL_0088: Expected F8, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm0,edx\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm1,r8d\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"mulsd xmm0,xmm0\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm3,edx\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm0,qword ptr [rcx+rax*8+20h]\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm2,r8d\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"mulsd xmm1,xmm1\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm3,xmm3\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm2,xmm2\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm1,qword ptr [rcx+rax*8+20h]\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"subsd xmm3,xmm2\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"subsd xmm0,xmm1\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"divsd xmm0,xmm3\"");
			return 0.0;
		}

		private static void Edt1D(double[] f, int n, double[] d, int[] v, double[] z)
		{
			//IL_0056: Expected Obj, but got I4
			//IL_0210: Expected Obj, but got I4
			//IL_0219: Expected Obj, but got I4
			//IL_00ef: Expected F8, but got I4
			//IL_02da: Unknown result type (might be due to invalid IL or missing references)
			//IL_02df: Expected Obj, but got Unknown
			//IL_016a: Unknown result type (might be due to invalid IL or missing references)
			//IL_016f: Expected Obj, but got Unknown
			//IL_027c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0281: Expected Obj, but got Unknown
			//IL_028a: Unknown result type (might be due to invalid IL or missing references)
			//IL_028f: Expected Obj, but got Unknown
			//IL_02b4: Expected F8, but got Obj
			//IL_012b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0130: Expected Obj, but got Unknown
			//IL_0261: Unknown result type (might be due to invalid IL or missing references)
			//IL_0266: Expected Obj, but got Unknown
			//IL_0198: Unknown result type (might be due to invalid IL or missing references)
			//IL_019d: Expected Obj, but got Unknown
			//IL_01e7: Expected Obj, but got I4
			//IL_01f0: Expected Obj, but got I4
			v[0] = 0;
			_ = -4167731427214848790L;
			_ = 5055640609639927018L;
			bool flag = n <= 1;
			int num = 1;
			object obj = 0;
			object obj5;
			object obj6;
			if (!flag)
			{
				bool flag2;
				do
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm3,r14d\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm0,ecx\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"mulsd xmm3,xmm3\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm2,r14d\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm3,qword ptr [r15+rax*8+20h]\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm1,ecx\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"mulsd xmm0,xmm0\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm2,xmm2\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm1,xmm1\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm0,qword ptr [r15+rcx*8+20h]\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"subsd xmm2,xmm1\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"subsd xmm3,xmm0\"");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"divsd xmm3,xmm2\"");
					double num2 = 0.0;
					while (true)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"comisd xmm0,xmm3\"");
						object obj2 = obj;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v149 @ stack_28+18]");
						if ((nint)obj2 < 0)
						{
							break;
						}
						obj--;
						double num3 = Intersect(f, num, v[obj]);
						num2 = num3;
					}
					object obj3 = obj + 1;
					v[obj3] = num;
					object obj4 = obj + 2;
					num++;
					_ = 5055640609639927018L;
					flag2 = num < n;
					obj = obj3;
				}
				while (flag2);
				obj5 = 0;
				obj6 = 0;
			}
			else
			{
				bool flag3 = n <= 0;
				obj5 = 0;
				obj6 = 0;
				if (flag3)
				{
					return;
				}
			}
			while (true)
			{
				object obj7 = obj5 + 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"comisd xmm0,qword ptr [rdi+rax*8+20h]\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v149 @ stack_28+18]");
				if ((nint)obj7 > 0)
				{
					obj5++;
					continue;
				}
				object obj8 = obj6 - v[obj5];
				object obj9 = obj6 + 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"mulsd xmm0,xmm0\"");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"addsd xmm0,qword ptr [r15+r8*8+20h]\"");
				d[obj6] = (double)obj8;
				if ((nint)obj9 < n)
				{
					continue;
				}
				break;
			}
		}
	}
}
