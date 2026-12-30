using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Button))]
public class ButtonLabelDim : MonoBehaviour
{
	[Tooltip("Text alpha multiplier while the button is locked")]
	[Range(0f, 1f)]
	[SerializeField]
	private float disabledAlpha = 0.4f;

	private Button button;

	private readonly List<(Text text, float alpha)> labels;

	private bool? shownInteractable;

	private void Awake()
	{
		Button component = GetComponent<Button>();
		button = component;
	}

	private unsafe void LateUpdate()
	{
		//IL_0024: Expected Obj, but got VT
		//IL_002c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0031: Expected Obj, but got Unknown
		//IL_004a: Unknown result type (might be due to invalid IL or missing references)
		//IL_004f: Expected Obj, but got Unknown
		//IL_0069: Expected Obj, but got I4
		//IL_00ac: Expected Obj, but got I4
		//IL_00b6: Expected Obj, but got I4
		//IL_0137: Expected I, but got Obj
		//IL_0241: Expected I, but got Obj
		//IL_01d8: Unknown result type (might be due to invalid IL or missing references)
		//IL_01dd: Expected Obj, but got Unknown
		//IL_02e6: Expected I, but got Obj
		//IL_01c3: Expected Obj, but got Ref
		//IL_01be: Expected native int or pointer, but got Obj
		bool flag = button.IsInteractable();
		object obj = (Nullable)shownInteractable >> 8;
		object obj2 = obj - flag;
		bool flag2 = obj2 == null;
		object obj3 = (Nullable)shownInteractable & flag2;
		bool flag3 = obj3 == null;
		object obj4 = !flag3;
		if (obj4 != null)
		{
			return;
		}
		bool? flag4 = flag;
		shownInteractable = flag4;
		Text[] componentsInChildren = GetComponentsInChildren<Text>(includeInactive: true);
		object obj5 = 0;
		object obj6 = 0;
		float item = default;
		(Text, float) tuple2 = default;
		List<(Text, float)>.Enumerator enumerator = default;
		UnityEngine.Object obj7 = default;
		while (true)
		{
			if ((nint)obj6 < componentsInChildren.Length)
			{
				if ((nint)obj5 >= componentsInChildren.Length)
				{
					break;
				}
				Text text = componentsInChildren[obj5];
				Predicate<(Text, float)> match = ((Text text, float alpha) l) =>
				{
					//IL_0014: Expected Obj, but got VT
					return (UnityEngine.Object)l == text;
				};
				bool flag5 = labels.Exists(match);
				nint num = unchecked((nint)null);
				if (!flag5)
				{
					if ((object)text != null)
					{
						Color color = text.color;
						(Text, float) tuple = (text, item);
						if (labels != null)
						{
							System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)labels, ((Text)(&tuple2), item));
							num = 0;
							goto IL_01cf;
						}
					}
					throw new NullReferenceException();
				}
				goto IL_01cf;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
			while (true)
			{
				if (enumerator.MoveNext())
				{
					if (!(obj7 != null))
					{
						continue;
					}
					if ((object)obj7 == null)
					{
						break;
					}
					nint num2 = (nint)obj7;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v672 @ r8_v11 (Il2CppClass<UnityEngine.Object>)+298] (should have been resolved before IL gen)");
					if (flag)
					{
						nint num3 = (nint)obj7;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v728 @ r8_v13 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
						continue;
					}
				}
				enumerator.Dispose();
				return;
			}
			throw new NullReferenceException();
			IL_01cf:
			obj5++;
			obj6 = obj5;
		}
		throw new IndexOutOfRangeException();
	}

	public static void AddTo(Button button)
	{
		if (button != null)
		{
			ButtonLabelDim component = button.GetComponent<ButtonLabelDim>();
			if (component == null)
			{
				GameObject gameObject = button.gameObject;
				ButtonLabelDim buttonLabelDim = gameObject.AddComponent<ButtonLabelDim>();
			}
		}
	}

	public ButtonLabelDim()
	{
		List<(Text, float)> list = new List<(Text, float)>();
		labels = list;
	}
}
