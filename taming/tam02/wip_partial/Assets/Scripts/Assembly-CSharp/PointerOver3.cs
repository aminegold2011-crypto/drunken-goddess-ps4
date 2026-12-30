using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class PointerOver3 : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Scale Settings")]
	public float hoverScale = 1.2f;

	[Header("Objects To Scale")]
	public Transform[] targetObjects;

	private Vector3[] originalScales;

	private Image targetImage;

	private void Start()
	{
		Image component = GetComponent<Image>();
		targetImage = component;
		Image image = targetImage;
		if (image.sprite != null)
		{
			Image image2 = targetImage;
			Texture2D texture = image2.sprite.texture;
			if (texture.isReadable)
			{
				targetImage.alphaHitTestMinimumThreshold = 0.01f;
			}
		}
	}

	private void Awake()
	{
		//IL_0073: Expected I, but got Obj
		//IL_00fb: Expected Obj, but got I4
		//IL_0104: Expected Obj, but got I4
		//IL_0243: Unknown result type (might be due to invalid IL or missing references)
		//IL_0248: Expected Obj, but got Unknown
		//IL_01ab: Unknown result type (might be due to invalid IL or missing references)
		//IL_01b0: Expected Obj, but got Unknown
		if (targetObjects != null)
		{
			Transform[] array = targetObjects;
			if (array.Length != 0)
			{
				goto IL_00bb;
			}
		}
		Transform[] array2 = new Transform[1];
		Transform transform = base.transform;
		if ((object)transform != null)
		{
			nint num = (nint)array2;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			if (obj == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj2 = default;
				throw obj2;
			}
		}
		array2[0] = transform;
		targetObjects = array2;
		goto IL_00bb;
		IL_00bb:
		Transform[] array3 = targetObjects;
		Vector3[] array4 = new Vector3[array3.Length];
		originalScales = array4;
		Transform[] array5 = targetObjects;
		object obj3 = 0;
		object obj4 = 0;
		while ((nint)obj4 < array5.Length)
		{
			Transform[] array6 = targetObjects;
			if (array6[obj3] != null)
			{
				Transform[] array7 = targetObjects;
				Vector3[] array8 = originalScales;
				Vector3 localScale = array7[obj3].localScale;
				object obj5 = obj3 * 2;
				object obj6 = obj3 + obj5;
				_ = localScale.x;
				_ = localScale.z;
			}
			array5 = targetObjects;
			obj3++;
			obj4 = obj3;
		}
	}

	public unsafe void OnPointerEnter(PointerEventData eventData)
	{
		//IL_0123: Expected Obj, but got I4
		//IL_012c: Expected Obj, but got I4
		//IL_00f8: Unknown result type (might be due to invalid IL or missing references)
		//IL_00fd: Expected Obj, but got Unknown
		//IL_0086: Unknown result type (might be due to invalid IL or missing references)
		//IL_008b: Expected Obj, but got Unknown
		//IL_00e0: Expected VT, but got Ref
		Transform[] array = targetObjects;
		object obj = 0;
		object obj2 = 0;
		object obj5 = default;
		while ((nint)obj2 < array.Length)
		{
			Transform[] array2 = targetObjects;
			if (array2[obj] != null)
			{
				Transform[] array3 = targetObjects;
				Vector3[] array4 = originalScales;
				Vector3 localScale = array3[obj].localScale;
				object obj3 = obj * 2;
				object obj4 = obj + obj3;
				_ = localScale.x;
				_ = localScale.z;
				Transform[] array5 = targetObjects;
				array5[obj].localScale = (Vector3)(&obj5);
			}
			array = targetObjects;
			obj++;
			obj2 = obj;
		}
	}

	public unsafe void OnPointerExit(PointerEventData eventData)
	{
		//IL_00bc: Expected Obj, but got I4
		//IL_00c5: Expected Obj, but got I4
		//IL_0091: Unknown result type (might be due to invalid IL or missing references)
		//IL_0096: Expected Obj, but got Unknown
		//IL_0079: Expected VT, but got Ref
		Transform[] array = targetObjects;
		object obj = 0;
		object obj2 = 0;
		object obj3 = default;
		while ((nint)obj2 < array.Length)
		{
			Transform[] array2 = targetObjects;
			if (array2[obj] != null)
			{
				Transform[] array3 = targetObjects;
				array3[obj].localScale = (Vector3)(&obj3);
			}
			array = targetObjects;
			obj++;
			obj2 = obj;
		}
	}

	private unsafe void OnDisable()
	{
		//IL_00bc: Expected Obj, but got I4
		//IL_00c5: Expected Obj, but got I4
		//IL_0091: Unknown result type (might be due to invalid IL or missing references)
		//IL_0096: Expected Obj, but got Unknown
		//IL_0079: Expected VT, but got Ref
		Transform[] array = targetObjects;
		object obj = 0;
		object obj2 = 0;
		object obj3 = default;
		while ((nint)obj2 < array.Length)
		{
			Transform[] array2 = targetObjects;
			if (array2[obj] != null)
			{
				Transform[] array3 = targetObjects;
				array3[obj].localScale = (Vector3)(&obj3);
			}
			array = targetObjects;
			obj++;
			obj2 = obj;
		}
	}
}
