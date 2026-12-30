using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public class TimerGauge : MonoBehaviour
	{
		[Tooltip("Area that holds the cells")]
		public RectTransform cellArea;

		[Tooltip("Plain white sprite used for the fills")]
		public Sprite fillSprite;

		[Header("Colors")]
		public Color firstCellColor;

		public Color lastCellColor;

		public Color dividerColor;

		public float dividerWidth;

		[HideInInspector]
		public List<Image> fills;

		public int CellCount
		{
			get
			{
				//IL_001d: Expected I4, but got Obj
				List<Image> list = fills;
				if (fills != null)
				{
					return list._size;
				}
				NullReferenceException ex = new NullReferenceException();
				return (int)ex;
			}
		}

		public unsafe void Build(int count)
		{
			//IL_00d0: Expected Obj, but got I4
			//IL_023a: Expected Obj, but got I
			//IL_0243: Expected Obj, but got I4
			//IL_029a: Expected Obj, but got I4
			//IL_0daa: Unknown result type (might be due to invalid IL or missing references)
			//IL_0daf: Expected I4, but got Unknown
			//IL_010c: Expected I, but got Obj
			//IL_07ef: Expected VT, but got Obj
			//IL_02bb: Expected VT, but got Obj
			//IL_0191: Expected Obj, but got I4
			//IL_08b2: Expected VT, but got Obj
			//IL_03ce: Expected VT, but got Obj
			//IL_084d: Expected I, but got Obj
			//IL_0341: Expected I, but got Obj
			//IL_0351: Expected Obj, but got I
			//IL_0965: Expected Obj, but got I4
			//IL_08e0: Expected I, but got Obj
			//IL_08f0: Expected Obj, but got I
			//IL_04c9: Expected Obj, but got I4
			//IL_03fc: Expected I, but got Obj
			//IL_040c: Expected Obj, but got I
			//IL_09b0: Expected Obj, but got I4
			//IL_0534: Expected Obj, but got I4
			//IL_0e41: Expected Obj, but got I4
			//IL_0e4f: Expected I, but got Obj
			//IL_0c3e: Expected Obj, but got I4
			//IL_0c4c: Expected I, but got Obj
			//IL_0a39: Expected VT, but got I4
			//IL_05bd: Expected VT, but got I4
			//IL_0a4b: Expected VT, but got I4
			//IL_0a58: Expected VT, but got I4
			//IL_05cf: Expected VT, but got I4
			//IL_0c70: Expected I, but got Obj
			//IL_0c90: Expected F4, but got I
			//IL_0c9d: Expected VT, but got I4
			//IL_0caa: Expected VT, but got I4
			//IL_0e72: Expected VT, but got I4
			//IL_0e84: Expected I4, but got I8
			//IL_0604: Expected Obj, but got I4
			//IL_060a: Expected Obj, but got I
			//IL_0a70: Expected Obj, but got I4
			//IL_0a79: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a7e: Expected Obj, but got Unknown
			//IL_0a87: Unknown result type (might be due to invalid IL or missing references)
			//IL_0a8c: Expected I4, but got Unknown
			//IL_0ee5: Expected VT, but got Ref
			//IL_0ef6: Expected VT, but got Ref
			//IL_0ac9: Expected I4, but got F4
			//IL_0ad2: Expected Obj, but got I4
			//IL_0ad8: Expected Obj, but got I
			//IL_06cf: Expected Obj, but got I4
			//IL_0afb: Expected I, but got Obj
			//IL_0b05: Expected I4, but got VT
			//IL_0b15: Expected Obj, but got I
			//IL_0b22: Expected VT, but got Ref
			//IL_0b3e: Expected Obj, but got I4
			//IL_0b5e: Expected I4, but got VT
			//IL_0733: Expected F4, but got I4
			//IL_06ab: Expected I4, but got VT
			//IL_06bc: Expected F4, but got I4
			//IL_0d38: Expected Obj, but got I4
			//IL_0d63: Expected Obj, but got I4
			//IL_0cc4: Expected I, but got Obj
			//IL_0cd4: Expected Obj, but got I
			//IL_0ce1: Expected VT, but got Ref
			//IL_0d0b: Expected Obj, but got I4
			//IL_0d13: Expected Obj, but got Ref
			//IL_0750: Unknown result type (might be due to invalid IL or missing references)
			//IL_0755: Expected Obj, but got Unknown
			//IL_0784: Expected Obj, but got I4
			//IL_07ad: Expected Obj, but got I4
			if (!(cellArea != null))
			{
				return;
			}
			Transform transform = cellArea;
			bool flag = (nint)cellArea < 0;
			bool flag2 = (object)cellArea == null;
			UnityEngine.Object obj = null;
			Type[] array = null;
			if (!flag2)
			{
				int childCount = cellArea.childCount;
				int num = childCount - 1;
				obj = null;
				array = null;
				UnityEngine.Object obj2 = null;
				Type[] array2 = null;
				if (flag)
				{
					goto IL_01b1;
				}
				while (true)
				{
					transform = cellArea;
					bool flag3 = (object)cellArea == null;
					obj = obj2;
					array = array2;
					if (flag3)
					{
						break;
					}
					Transform child = cellArea.GetChild(num);
					bool flag4 = (object)child == null;
					obj = (UnityEngine.Object)num;
					array = null;
					if (flag4)
					{
						break;
					}
					GameObject obj3 = child.gameObject;
					bool isPlaying = Application.isPlaying;
					nint num2 = (nint)typeof(UnityEngine.Object);
					bool flag5;
					if (!isPlaying)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v985 @ rcx_v25 (Il2CppClass<UnityEngine.Object>)+E4]");
						flag5 = (nint)0 < (nint)0;
						UnityEngine.Object.DestroyImmediate(obj3);
						obj = null;
					}
					else
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v985 @ rcx_v25 (Il2CppClass<UnityEngine.Object>)+E4]");
						flag5 = (nint)0 < (nint)0;
						UnityEngine.Object.Destroy(obj3);
						obj = null;
					}
					num--;
					object obj4 = !flag5;
					array = null;
					obj2 = obj;
					array2 = null;
					if (obj4 != null)
					{
						continue;
					}
					goto IL_01b1;
				}
			}
			goto IL_0b6c;
			IL_0de1:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
			Type type = default;
			throw type;
			IL_01b1:
			transform = (Transform)(object)fills;
			Transform transform2;
			int num16 = default;
			int num22 = default;
			if (fills != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v696 @ rcx_v17 (UnityEngine.Transform)+1C]");
				_ = (nint)0 + (nint)1;
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v696 @ rcx_v17 (UnityEngine.Transform)+18]");
				object obj5 = default;
				if ((nint)0 > (nint)0)
				{
					IntPtr cachedPtr = ((UnityEngine.Object)transform).m_CachedPtr;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v696 @ rcx_v17 (UnityEngine.Transform)+18]");
					Array.Clear((Array)(nint)cachedPtr, 0, 0);
					obj5 = 0;
				}
				if (count <= 0)
				{
					goto IL_07bb;
				}
				float num4 = default;
				float num3 = num4;
				int num5 = 0;
				float num7 = default;
				float num6 = num7;
				int num9 = default;
				int num8 = num9;
				float num11 = default;
				float num10 = num11;
				object obj6 = 0;
				object obj7 = obj5;
				object obj8 = default;
				Type type2 = default;
				object obj10 = default;
				object obj11 = default;
				while (true)
				{
					int num12 = obj6 + 1;
					string text = num5.ToString();
					string text2 = "Cell" + text;
					Type[] array3 = new Type[2];
					Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					bool flag6 = array3 == null;
					num4 = num3;
					num7 = num6;
					num9 = num8;
					num11 = num10;
					obj5 = obj7;
					obj = null;
					array = null;
					transform = (Transform)(object)typeof(RectTransform);
					if (flag6)
					{
						break;
					}
					if ((object)typeFromHandle != null)
					{
						nint num13 = (nint)array3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1186 @ rdx_v82 (Il2CppClass<System.Type[]>)+40]");
						obj = (UnityEngine.Object)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag7 = obj8 == null;
						num4 = num3;
						num7 = num6;
						num9 = num8;
						num11 = num10;
						obj5 = obj7;
						array = null;
						transform = (Transform)(object)typeFromHandle;
						if (flag7)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw type2;
						}
					}
					array3[0] = typeFromHandle;
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
					if ((object)typeFromHandle2 != null)
					{
						nint num14 = (nint)array3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1411 @ rdx_v80 (Il2CppClass<System.Type[]>)+40]");
						object obj9 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag8 = obj10 == null;
						num4 = num3;
						num7 = num6;
						num9 = num8;
						num11 = num10;
						obj5 = obj7;
						array = null;
						Type type3 = typeFromHandle2;
						if (flag8)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw obj11;
						}
					}
					array3[1] = typeFromHandle2;
					GameObject gameObject = new GameObject(text2, array3);
					bool flag9 = (object)gameObject == null;
					num4 = num3;
					num7 = num6;
					num9 = num8;
					num11 = num10;
					obj5 = 0;
					obj = (UnityEngine.Object)(object)text2;
					array = array3;
					transform = (Transform)(object)gameObject;
					if (flag9)
					{
						break;
					}
					transform2 = gameObject.transform;
					bool flag10 = (object)transform2 == null;
					num4 = num3;
					num7 = num6;
					num9 = num8;
					num11 = num10;
					obj5 = 0;
					obj = (UnityEngine.Object)(object)typeof(RectTransform);
					array = array3;
					transform = (Transform)(object)gameObject;
					if (flag10)
					{
						break;
					}
					bool flag11 = (object)transform2.GetType() != typeof(RectTransform);
					Transform transform3 = null;
					if (!flag11)
					{
						transform3 = transform2;
					}
					bool flag12 = (object)transform3 == null;
					num4 = num3;
					num7 = num6;
					num9 = num8;
					num11 = num10;
					obj5 = 0;
					nint num15 = (nint)typeof(RectTransform);
					array = array3;
					if (!flag12)
					{
						transform3.SetParent(cellArea, worldPositionStays: false);
						((RectTransform)transform3).anchorMin = (Vector2)num16;
						((RectTransform)transform3).anchorMax = (Vector2)num16;
						nint num17 = (nint)typeof(Vector2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1565 @ rax_v102 (Il2CppClass<UnityEngine.Vector2>)+B8]");
						nint num18 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1566 @ rdx_v69 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
						num11 = 0f;
						((RectTransform)transform3).offsetMax = (Vector2)num16;
						((RectTransform)transform3).offsetMin = (Vector2)num16;
						Image component = gameObject.GetComponent<Image>();
						bool flag13 = (object)component == null;
						num4 = num3;
						num7 = num6;
						num9 = count;
						obj5 = 0;
						obj = (UnityEngine.Object)0;
						array = null;
						transform = (Transform)(object)gameObject;
						if (flag13)
						{
							break;
						}
						component.sprite = fillSprite;
						component.type = Image.Type.Filled;
						component.fillMethod = Image.FillMethod.Horizontal;
						component.fillOrigin = 0;
						component.fillAmount = 0f;
						component.raycastTarget = false;
						int num19;
						if (count <= 1)
						{
							num19 = (int)firstCellColor;
							num9 = count;
							num11 = 0f;
						}
						else
						{
							object obj12 = count - 1;
							num6 = (float)obj6 / (float)obj12;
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
							object obj13 = num16 - num16;
							float num20 = (float)obj13 * num6;
							num3 = num20 + (float)num16;
							object obj14 = num16 - num16;
							float num21 = (float)obj14 * num6;
							num11 = num21 + (float)num16;
							num22 = num16;
							num19 = num16;
							num9 = num16;
						}
						nint num23 = (nint)component;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1744 @ r8_v46 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
						array = (Type[])0;
						component.color = (Color)(&num22);
						bool flag14 = fills == null;
						num4 = num3;
						num7 = num6;
						obj5 = 0;
						obj = (UnityEngine.Object)(&num22);
						transform = (Transform)(object)fills;
						if (flag14)
						{
							break;
						}
						fills.Add(component);
						obj6++;
						bool flag15 = (nint)obj6 < count;
						num4 = num3;
						num22 = num19;
						num7 = num6;
						obj5 = 0;
						num22 = num19;
						num5 = num12;
						num8 = num9;
						num10 = num11;
						obj7 = 0;
						if (flag15)
						{
							continue;
						}
						goto IL_07bb;
					}
					goto IL_0f3a;
				}
			}
			goto IL_0b6c;
			IL_0b6c:
			throw new NullReferenceException();
			IL_0f3a:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			Transform transform4 = transform2;
			goto IL_0de1;
			IL_07bb:
			if (count <= 1)
			{
				return;
			}
			int num24 = default;
			object obj15 = default;
			object obj17 = default;
			object obj18 = default;
			int num30 = default;
			float num32 = default;
			while (true)
			{
				string text3 = num24.ToString();
				string text4 = "Divider" + text3;
				Type[] array4 = new Type[2];
				Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag16 = array4 == null;
				obj = null;
				array = null;
				transform = (Transform)(object)typeof(RectTransform);
				if (flag16)
				{
					break;
				}
				if ((object)typeFromHandle3 != null)
				{
					nint num25 = (nint)array4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1363 @ rdx_v51 (Il2CppClass<System.Type[]>)+40]");
					nint num15 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag17 = obj15 == null;
					array = null;
					transform4 = (Transform)(object)typeFromHandle3;
					if (flag17)
					{
						goto IL_0de1;
					}
				}
				array4[0] = typeFromHandle3;
				Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle4 != null)
				{
					nint num26 = (nint)array4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1436 @ rdx_v49 (Il2CppClass<System.Type[]>)+40]");
					object obj16 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					bool flag18 = obj17 == null;
					array = null;
					Type type4 = typeFromHandle4;
					if (flag18)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						throw obj18;
					}
				}
				array4[1] = typeFromHandle4;
				GameObject gameObject2 = new GameObject(text4, array4);
				bool flag19 = (object)gameObject2 == null;
				object obj5 = 0;
				obj = (UnityEngine.Object)(object)text4;
				array = array4;
				transform = (Transform)(object)gameObject2;
				if (flag19)
				{
					break;
				}
				Transform transform5 = gameObject2.transform;
				bool flag20 = (object)transform5 == null;
				obj5 = 0;
				obj = (UnityEngine.Object)(object)typeof(RectTransform);
				array = array4;
				transform = (Transform)(object)gameObject2;
				if (flag20)
				{
					break;
				}
				bool flag21 = (object)transform5.GetType() != typeof(RectTransform);
				Transform transform6 = null;
				if (!flag21)
				{
					transform6 = transform5;
				}
				bool flag22 = (object)transform6 == null;
				obj5 = 0;
				nint num27 = (nint)typeof(RectTransform);
				array = array4;
				if (!flag22)
				{
					transform6.SetParent(cellArea, worldPositionStays: false);
					((RectTransform)transform6).anchorMin = (Vector2)num16;
					((RectTransform)transform6).anchorMax = (Vector2)num16;
					((RectTransform)transform6).sizeDelta = (Vector2)num16;
					((RectTransform)transform6).anchoredPosition = (Vector2)num16;
					int num28 = (int)(num24 & 0x80000001L);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67DC]");
					if ((nint)0 < (nint)0)
					{
						object obj19 = num28 - 1;
						object obj20 = obj19 | -2;
						num28 = obj20 + 1;
					}
					float num29 = ((num28 != 0) ? (-1.5f) : 1.5f);
					float num11 = num29 * ((float)Math.PI / 180f);
					Quaternion quaternion = Quaternion.Euler((Vector3)(&num22));
					transform6.localRotation = (Quaternion)(&num30);
					Image component2 = gameObject2.GetComponent<Image>();
					bool flag23 = (object)component2 == null;
					int num9 = (int)quaternion.x;
					obj5 = 0;
					obj = (UnityEngine.Object)0;
					array = null;
					transform = (Transform)(object)gameObject2;
					if (flag23)
					{
						break;
					}
					nint num31 = (nint)component2;
					num9 = (int)dividerColor;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1699 @ r8_v27 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
					obj5 = 0;
					component2.color = (Color)(&num32);
					component2.raycastTarget = false;
					object obj21 = num24 + 1;
					bool flag24 = (nint)obj21 < count;
					num22 = num16;
					num30 = (int)dividerColor;
					if (!flag24)
					{
						return;
					}
					continue;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				throw new IndexOutOfRangeException();
			}
			goto IL_0b6c;
		}

		public void SetTime(float elapsed, float[] stageEnds)
		{
			//IL_00c6: Expected F4, but got I4
			//IL_01a9: Expected F4, but got I4
			if (stageEnds == null)
			{
				return;
			}
			List<Image> list = fills;
			if (list._size != stageEnds.Length)
			{
				goto IL_009d;
			}
			if (list._size > 0)
			{
				Image image = list[0];
				if (image == null)
				{
					goto IL_009d;
				}
			}
			goto IL_00ae;
			IL_00ae:
			List<Image> list2 = fills;
			float num = 0f;
			int num2 = 0;
			for (int num3 = 0; num3 < list2._size; num3 = num2)
			{
				float num4 = stageEnds[num2] - num;
				if (0.0001f > num4)
				{
					num4 = 0.0001f;
				}
				Image image2 = fills[num2];
				float num5 = elapsed - num;
				float num6 = num5 / num4;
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
				image2.fillAmount = num6;
				list2 = fills;
				num2++;
				num = stageEnds[num2];
			}
			return;
			IL_009d:
			Build(stageEnds.Length);
			goto IL_00ae;
		}

		public TimerGauge()
		{
			Color color = default;
			firstCellColor = color;
			lastCellColor = color;
			dividerWidth = 3f;
			dividerColor = color;
			List<Image> list = new List<Image>();
			fills = list;
		}
	}
}
