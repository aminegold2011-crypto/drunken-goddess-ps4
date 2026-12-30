using System;
using System.Collections;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace WRMY.Lobby
{
	public class ChatStageBox : MonoBehaviour
	{
		private static readonly string[] PartNames = new string[5] { "ArinBox", "NormalBox", "NarrationBox", "NameText", "DialogueText" };

		private RectTransform[] _parts;

		private Transform _standing;

		private Vector2[] _lastSet;

		private Vector2[] _applied;

		private void Awake()
		{
			//IL_0084: Expected Obj, but got I4
			//IL_0233: Unknown result type (might be due to invalid IL or missing references)
			//IL_0238: Expected Obj, but got Unknown
			string[] partNames = PartNames;
			RectTransform[] parts = new RectTransform[partNames.Length];
			_parts = parts;
			string[] partNames2 = PartNames;
			Vector2[] lastSet = new Vector2[partNames2.Length];
			_lastSet = lastSet;
			string[] partNames3 = PartNames;
			Vector2[] applied = new Vector2[partNames3.Length];
			_applied = applied;
			object obj = 0;
			while (true)
			{
				string[] partNames4 = PartNames;
				if ((nint)obj >= partNames4.Length)
				{
					break;
				}
				RectTransform[] parts2 = _parts;
				Transform transform = base.transform;
				string[] partNames5 = PartNames;
				Transform transform2 = transform.Find(partNames5[obj]);
				bool flag = (object)transform2 == null;
				Transform transform3 = null;
				if (!flag)
				{
					bool flag2 = (object)transform2.GetType() != typeof(RectTransform);
					transform3 = null;
					if (!flag2)
					{
						transform3 = transform2;
					}
				}
				parts2[obj] = (RectTransform)transform3;
				RectTransform[] parts3 = _parts;
				if (parts3[obj] != null)
				{
					RectTransform[] parts4 = _parts;
					Vector2[] lastSet2 = _lastSet;
					Vector2 anchoredPosition = parts4[obj].anchoredPosition;
				}
				obj++;
			}
			Transform transform4 = base.transform;
			Transform standing = transform4.Find("StandingCG");
			_standing = standing;
		}

		private unsafe string Lead(string cast)
		{
			//IL_034f: Expected Obj, but got Ref
			//IL_036b: Expected Obj, but got Ref
			//IL_009d: Expected I, but got Obj
			//IL_00b4: Expected Obj, but got Ref
			//IL_00c2: Expected I, but got Obj
			//IL_00e8: Expected I, but got Obj
			//IL_00f8: Expected Obj, but got I
			//IL_011e: Expected Obj, but got Ref
			//IL_012c: Expected I, but got Obj
			//IL_0152: Expected Obj, but got I
			//IL_0179: Expected Obj, but got Ref
			//IL_0187: Expected I, but got Obj
			//IL_01c1: Expected Obj, but got Ref
			//IL_01c6: Expected I, but got Obj
			//IL_0226: Expected Obj, but got Ref
			//IL_022b: Expected I, but got Obj
			//IL_028e: Expected Obj, but got Ref
			//IL_0293: Expected I, but got Obj
			//IL_02d3: Expected Obj, but got I4
			//IL_0318: Expected Obj, but got I4
			if (cast != null && _standing != null)
			{
				IEnumerator enumerator = _standing.GetEnumerator();
				IntPtr intPtr = default;
				object obj = default;
				ChatStageBox chatStageBox = default;
				while (true)
				{
					if (intPtr != (IntPtr)0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
						if (obj == null)
						{
							break;
						}
						bool flag = intPtr == (IntPtr)0;
						Transform transform = null;
						if (!flag)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							nint num = (nint)typeof(Transform);
							bool flag2 = (object)chatStageBox == null;
							object obj2 = (object)(&intPtr);
							nint num2 = (nint)typeof(Transform);
							nint num3 = intPtr;
							ChatStageBox chatStageBox2 = chatStageBox;
							if (flag2)
							{
								throw new NullReferenceException();
							}
							num3 = (nint)chatStageBox;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v230 @ rdx_v17 (Il2CppClass<UnityEngine.Transform>)+130]");
							object obj3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v450 @ r8_v8 (Il2CppClass<WRMY.Lobby.ChatStageBox>)+130]");
							nint num4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v230 @ rdx_v17 (Il2CppClass<UnityEngine.Transform>)+130]");
							bool flag3 = num4 < 0;
							obj2 = (object)(&intPtr);
							num2 = (nint)typeof(Transform);
							chatStageBox2 = chatStageBox;
							if (!flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v450 @ r8_v8 (Il2CppClass<WRMY.Lobby.ChatStageBox>)+C8]");
								object obj4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v503 @ rax_v34+FFFFFFF8+v502 @ rax_v33*8]");
								bool flag4 = 0 != (nint)typeof(Transform);
								obj2 = (object)(&intPtr);
								num2 = (nint)typeof(Transform);
								chatStageBox2 = chatStageBox;
								if (!flag4)
								{
									GameObject gameObject = chatStageBox.gameObject;
									bool flag5 = (object)gameObject == null;
									obj2 = (object)(&intPtr);
									num2 = unchecked((nint)null);
									chatStageBox2 = chatStageBox;
									if (!flag5)
									{
										if (!gameObject.activeInHierarchy)
										{
											continue;
										}
										string text = chatStageBox.name;
										bool flag6 = text == null;
										obj2 = (object)(&intPtr);
										num2 = unchecked((nint)null);
										chatStageBox2 = chatStageBox;
										if (!flag6)
										{
											if (text.Length <= cast.Length)
											{
												continue;
											}
											string text2 = chatStageBox.name;
											bool flag7 = text2 == null;
											obj2 = (object)(&intPtr);
											num2 = unchecked((nint)null);
											chatStageBox2 = chatStageBox;
											if (!flag7)
											{
												bool flag8 = text2.StartsWith(cast, StringComparison.OrdinalIgnoreCase);
												bool flag9 = !flag8;
												object obj5 = 0;
												if (!flag9)
												{
													string cast2 = chatStageBox.name;
													bool flag10 = ChatStage.TryGet(cast2, out var _);
													bool flag11 = !flag10;
													obj5 = 0;
													if (!flag11)
													{
														string result = chatStageBox.name;
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDC40");
														return result;
													}
												}
												continue;
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				object obj6 = (object)(&intPtr);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
				object obj7 = (object)(&intPtr);
				object obj8 = default;
				obj7 = obj8;
				if (obj8 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				}
			}
			return cast;
		}

		private void LateUpdate()
		{
			//IL_009d: Expected Obj, but got I4
			//IL_0375: Expected Obj, but got VT
			//IL_0267: Expected Obj, but got I4
			//IL_005b: Expected Obj, but got I4
			//IL_0076: Expected Obj, but got VT
			//IL_0086: Expected VT, but got I
			//IL_008f: Expected Obj, but got I4
			//IL_011d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0122: Expected Obj, but got Unknown
			//IL_0132: Unknown result type (might be due to invalid IL or missing references)
			//IL_0137: Expected Obj, but got Unknown
			//IL_0167: Invalid comparison between F4 and Obj
			//IL_029c: Unknown result type (might be due to invalid IL or missing references)
			//IL_02a1: Expected Obj, but got Unknown
			//IL_01af: Unknown result type (might be due to invalid IL or missing references)
			//IL_01b4: Expected VT, but got Unknown
			//IL_01c4: Unknown result type (might be due to invalid IL or missing references)
			//IL_01c9: Expected VT, but got Unknown
			//IL_02ae: Unknown result type (might be due to invalid IL or missing references)
			//IL_02b3: Expected Obj, but got Unknown
			//IL_02c0: Expected Obj, but got VT
			//IL_02c8: Unknown result type (might be due to invalid IL or missing references)
			//IL_02cd: Expected Obj, but got Unknown
			//IL_02f4: Expected VT, but got Obj
			//IL_02fc: Unknown result type (might be due to invalid IL or missing references)
			//IL_0301: Expected VT, but got Unknown
			//IL_030a: Invalid comparison between F4 and VT
			object obj;
			string text;
			if (!ChatStage.Active)
			{
				if (!ChatStage.Preview)
				{
					obj = 0;
					goto IL_035d;
				}
				text = ChatStage.PreviewCast;
			}
			else
			{
				text = Lead(ChatStage.Cast);
			}
			bool flag = text == null;
			obj = 0;
			ChatStageCast chatStageCast;
			Vector2 vector;
			if (!flag)
			{
				bool flag2 = ChatStage.TryGet(text, out var layout);
				bool flag3 = !flag2;
				obj = 0;
				if (!flag3)
				{
					chatStageCast = (ChatStageCast)layout.boxOffset;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v126 @ stack_18_v12 (WRMY.Lobby.ChatStageCast)+28]");
					vector = (Vector2)0;
					obj = 0;
					goto IL_027a;
				}
			}
			goto IL_035d;
			IL_027a:
			RectTransform[] parts = _parts;
			object obj2 = obj;
			object obj5 = default;
			Vector2 vector3 = default;
			Vector2 vector5;
			while ((nint)obj2 < parts.Length)
			{
				RectTransform[] parts2 = _parts;
				if (parts2[obj] != null)
				{
					Vector2 anchoredPosition = parts2[obj].anchoredPosition;
					Vector2[] lastSet = _lastSet;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v349 @ rcx_v14 (UnityEngine.Vector2[])+20+v317 @ rbx_v4*8]");
					object obj3 = anchoredPosition - 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v349 @ rcx_v14 (UnityEngine.Vector2[])+24+v317 @ rbx_v4*8]");
					object obj4 = obj5 - 0;
					object obj6 = obj4 * obj4;
					object obj7 = obj3 * obj3;
					object obj8 = obj6 + obj7;
					Vector2 vector2;
					Vector2 vector4;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj8))
					{
						vector2 = vector3;
						vector4 = anchoredPosition;
					}
					else
					{
						Vector2[] applied = _applied;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v350 @ rcx_v20 (UnityEngine.Vector2[])+20+v317 @ rbx_v4*8]");
						vector4 = anchoredPosition - 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v350 @ rcx_v20 (UnityEngine.Vector2[])+24+v317 @ rbx_v4*8]");
						vector2 = (Vector2)(obj5 - 0);
					}
					object obj9 = chatStageCast + vector4;
					object obj10 = vector + vector2;
					object obj11 = obj9 - anchoredPosition;
					object obj12 = obj10 - obj5;
					object obj13 = obj12 * obj12;
					vector5 = (Vector2)(obj11 * obj11);
					Vector2 vector6 = obj13 + vector5;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref vector6))
					{
						parts2[obj].anchoredPosition = vector3;
						vector6 = vector3;
					}
					Vector2[] lastSet2 = _lastSet;
					Vector2[] applied2 = _applied;
				}
				parts = _parts;
				obj++;
				obj2 = obj;
			}
			return;
			IL_035d:
			vector5 = vector3;
			vector = vector3;
			chatStageCast = (ChatStageCast)vector3;
			goto IL_027a;
		}

		private void OnDestroy()
		{
			//IL_0018: Expected Obj, but got I4
			//IL_0021: Expected Obj, but got I4
			//IL_018e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0193: Expected Obj, but got Unknown
			//IL_00ae: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b3: Expected Obj, but got Unknown
			//IL_00c3: Unknown result type (might be due to invalid IL or missing references)
			//IL_00c8: Expected Obj, but got Unknown
			//IL_00ef: Expected VT, but got Obj
			//IL_00f8: Invalid comparison between F4 and VT
			//IL_0153: Unknown result type (might be due to invalid IL or missing references)
			//IL_0158: Expected Obj, but got Unknown
			if (_parts == null)
			{
				return;
			}
			RectTransform[] parts = _parts;
			object obj = 0;
			object obj2 = 0;
			object obj5 = default;
			Vector2 vector2 = default;
			while ((nint)obj2 < parts.Length)
			{
				RectTransform[] parts2 = _parts;
				if (parts2[obj] != null)
				{
					RectTransform[] parts3 = _parts;
					Vector2 anchoredPosition = parts3[obj].anchoredPosition;
					Vector2[] lastSet = _lastSet;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v252 @ rcx_v14 (UnityEngine.Vector2[])+20+v120 @ rbx_v3*8]");
					object obj3 = anchoredPosition - 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v252 @ rcx_v14 (UnityEngine.Vector2[])+24+v120 @ rbx_v3*8]");
					object obj4 = obj5 - 0;
					object obj6 = obj4 * obj4;
					object obj7 = obj3 * obj3;
					Vector2 vector = (Vector2)(obj6 + obj7);
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) > System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref vector))
					{
						RectTransform[] parts4 = _parts;
						Vector2 anchoredPosition2 = parts4[obj].anchoredPosition;
						Vector2[] applied = _applied;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v235 @ rdx_v9 (UnityEngine.Vector2[])+24+v120 @ rbx_v3*8]");
						obj7 = obj5 - 0;
						parts4[obj].anchoredPosition = vector2;
						vector = vector2;
					}
				}
				parts = _parts;
				obj++;
				obj2 = obj;
			}
		}
	}
}
