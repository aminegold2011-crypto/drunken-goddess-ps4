using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;

[RequireComponent(typeof(SkeletonGraphic))]
public class SpineClipRaycastFilter : MonoBehaviour, ICanvasRaycastFilter
{
	[SerializeField]
	private string clipSlotName;

	private SkeletonGraphic skeletonGraphic;

	private float[] worldVertices;

	private void Awake()
	{
		SkeletonGraphic component = GetComponent<SkeletonGraphic>();
		skeletonGraphic = component;
	}

	public bool IsRaycastLocationValid(Vector2 screenPoint, Camera eventCamera)
	{
		//IL_009e: Expected I, but got Obj
		//IL_00a6: Expected I, but got Obj
		//IL_00b6: Expected Obj, but got I
		//IL_0136: Expected Obj, but got I4
		//IL_00f2: Expected Obj, but got I
		//IL_0128: Expected Obj, but got I4
		//IL_01b4: Expected Obj, but got VT
		//IL_01c4: Unknown result type (might be due to invalid IL or missing references)
		//IL_01c9: Expected Obj, but got Unknown
		//IL_02a7: Expected Obj, but got I
		//IL_02ea: Expected Obj, but got I4
		//IL_0572: Expected I4, but got Obj
		//IL_02f8: Unknown result type (might be due to invalid IL or missing references)
		//IL_02fd: Expected Obj, but got Unknown
		//IL_0348: Unknown result type (might be due to invalid IL or missing references)
		//IL_034d: Expected Obj, but got Unknown
		//IL_03d0: Expected Obj, but got I4
		//IL_0432: Expected Obj, but got I4
		//IL_057b: Unknown result type (might be due to invalid IL or missing references)
		//IL_0580: Expected Obj, but got Unknown
		Skeleton skeleton = this.skeletonGraphic.Skeleton;
		Slot slot;
		object obj3;
		if (skeleton != null)
		{
			slot = skeleton.FindSlot(clipSlotName);
			if (slot != null)
			{
				Attachment attachment = slot.attachment;
				if (slot.attachment != null)
				{
					nint num = (nint)typeof(ClippingAttachment);
					nint num2 = (nint)attachment;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v83 @ r8_v6 (Il2CppClass<Spine.ClippingAttachment>)+130]");
					object obj = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v394 @ rax_v12 (Il2CppClass<Spine.Attachment>)+130]");
					nint num3 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v83 @ r8_v6 (Il2CppClass<Spine.ClippingAttachment>)+130]");
					if (num3 >= 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v394 @ rax_v12 (Il2CppClass<Spine.Attachment>)+C8]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v408 @ rax_v39+FFFFFFF8+v395 @ rcx_v8*8]");
						if (0 == (nint)typeof(ClippingAttachment))
						{
							obj3 = 1;
							goto IL_0542;
						}
					}
					obj3 = 0;
					goto IL_0542;
				}
			}
		}
		goto IL_0534;
		IL_0274:
		Attachment attachment2;
		((VertexAttachment)attachment2).ComputeWorldVertices(slot, worldVertices);
		float[] array = worldVertices;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ rdi_v7 (Spine.Attachment)+38]");
		object obj4 = -2;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ rdi_v7 (Spine.Attachment)+38]");
		bool flag = (nint)0 <= (nint)0;
		bool result = false;
		float num4;
		float num13;
		if (!flag)
		{
			bool flag2 = false;
			object obj5 = 0;
			while (true)
			{
				if ((nint)obj5 < array.Length)
				{
					object obj6 = obj5 + 1;
					if ((nint)obj6 < array.Length && (nint)obj4 < array.Length)
					{
						object obj7 = obj4 + 1;
						if ((nint)obj7 < array.Length)
						{
							bool flag3 = array[obj7] < num4;
							float num5 = array[obj7] - num4;
							bool flag4 = num5 == 0f;
							bool flag5 = !flag3;
							bool flag6 = !flag4;
							object obj8 = flag6 & flag5;
							bool flag7 = array[obj6] < num4;
							float num6 = array[obj6] - num4;
							bool flag8 = num6 == 0f;
							bool flag9 = !flag7;
							bool flag10 = !flag8;
							object obj9 = flag10 & flag9;
							if (obj9 != obj8)
							{
								float num7 = array[obj7] - array[obj6];
								float num8 = num4 - array[obj6];
								float num9 = array[obj4] - array[obj5];
								float num10 = num9 * num8;
								float num11 = num10 / num7;
								float num12 = num11 + array[obj5];
								if (num12 > num13)
								{
									bool flag11 = !flag2;
									flag2 = flag11;
								}
							}
							object obj10 = obj5 + 2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ rdi_v7 (Spine.Attachment)+38]");
							bool flag12 = (nint)obj10 < 0;
							result = flag2;
							obj4 = obj5;
							obj5 = obj10;
							if (!flag12)
							{
								break;
							}
							continue;
						}
					}
				}
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
			}
		}
		return result;
		IL_0542:
		bool flag13 = obj3 == null;
		attachment2 = null;
		if (!flag13)
		{
			attachment2 = slot.attachment;
		}
		if (attachment2 != null)
		{
			RectTransform rectTransform = this.skeletonGraphic.rectTransform;
			if (RectTransformUtility.ScreenPointToLocalPointInRectangle(rectTransform, screenPoint, eventCamera, out var localPoint))
			{
				SkeletonGraphic skeletonGraphic = this.skeletonGraphic;
				object obj11 = localPoint - skeletonGraphic.meshOffset;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v92 @ rax_v18 (Spine.Unity.SkeletonGraphic)+144]");
				object obj13 = default;
				object obj12 = obj13 - 0;
				float num8 = skeletonGraphic.meshScale;
				num13 = (float)obj11 / skeletonGraphic.meshScale;
				num4 = (float)obj12 / skeletonGraphic.meshScale;
				if (worldVertices != null)
				{
					float[] array2 = worldVertices;
					int num14 = array2.Length;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ rdi_v7 (Spine.Attachment)+38]");
					if ((nint)num14 >= (nint)0)
					{
						goto IL_0274;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v79 @ rdi_v7 (Spine.Attachment)+38]");
				float[] array3 = new float[0];
				worldVertices = array3;
				goto IL_0274;
			}
			return false;
		}
		goto IL_0534;
		IL_0534:
		return true;
	}

	private static bool ContainsPoint(float[] vertices, int length, Vector2 p)
	{
		//IL_000e: Expected Obj, but got I4
		//IL_0040: Expected Obj, but got I4
		//IL_028b: Expected I4, but got Obj
		//IL_0057: Unknown result type (might be due to invalid IL or missing references)
		//IL_005c: Expected Obj, but got Unknown
		//IL_00a7: Unknown result type (might be due to invalid IL or missing references)
		//IL_00ac: Expected Obj, but got Unknown
		//IL_00de: Invalid comparison between F4 and Obj
		//IL_012f: Expected Obj, but got I4
		//IL_0140: Invalid comparison between F4 and Obj
		//IL_0191: Expected Obj, but got I4
		//IL_0294: Unknown result type (might be due to invalid IL or missing references)
		//IL_0299: Expected Obj, but got Unknown
		//IL_0245: Invalid comparison between F4 and VT
		object obj = length - 2;
		bool flag = length <= 0;
		bool result = false;
		if (!flag)
		{
			object obj2 = 0;
			bool flag2 = false;
			object obj5 = default;
			while (true)
			{
				if ((nint)obj2 < vertices.Length)
				{
					object obj3 = obj2 + 1;
					if ((nint)obj3 < vertices.Length && (nint)obj < vertices.Length)
					{
						object obj4 = obj + 1;
						if ((nint)obj4 < vertices.Length)
						{
							float num = vertices[obj4];
							bool flag3 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj5);
							float num2 = vertices[obj4] - (float)obj5;
							bool flag4 = num2 == 0f;
							bool flag5 = !flag3;
							bool flag6 = !flag4;
							object obj6 = flag6 & flag5;
							float num3 = vertices[obj3];
							bool flag7 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num3) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj5);
							float num4 = vertices[obj3] - (float)obj5;
							bool flag8 = num4 == 0f;
							bool flag9 = !flag7;
							bool flag10 = !flag8;
							object obj7 = flag10 & flag9;
							if (obj7 != obj6)
							{
								float num5 = vertices[obj4] - vertices[obj3];
								float num6 = (float)obj5 - vertices[obj3];
								float num7 = vertices[obj] - vertices[obj2];
								float num8 = num7 * num6;
								float num9 = num8 / num5;
								float num10 = num9 + vertices[obj2];
								if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num10) > System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref p))
								{
									bool flag11 = !flag2;
									flag2 = flag11;
								}
							}
							obj2 += 2;
							bool flag12 = (nint)obj2 < length;
							result = flag2;
							obj = obj2;
							if (!flag12)
							{
								break;
							}
							continue;
						}
					}
				}
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
			}
		}
		return result;
	}

	public SpineClipRaycastFilter()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7462]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		clipSlotName = "Cut_Cliping";
	}
}
