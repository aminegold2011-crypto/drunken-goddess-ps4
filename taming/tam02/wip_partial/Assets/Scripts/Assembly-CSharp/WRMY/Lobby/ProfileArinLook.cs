using System;
using System.Collections;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public static class ProfileArinLook
	{
		[StructLayout((LayoutKind)3)]
		[CompilerGenerated]
		private struct _003C_003Ec__DisplayClass20_0
		{
			public StringBuilder sb;

			public List<string> tokens;

			public Dictionary<string, float> widths;

			public TextGenerator gen;

			public TextGenerationSettings settings;
		}

		private static readonly int[][] Faces;

		private const string Lv5Name = "Lv5";

		private const string Lv5Folder = "ProfileArin/lv5_";

		private static readonly string[] UsualLayers;

		private static readonly string[] OffLayers;

		private static readonly string[] ValueNames;

		private static readonly string[] LangObjects;

		private const float ThoughtsGap = 24f;

		private const float WindowBottomMargin = 40f;

		private const int ThoughtsMinFont = 18;

		private static readonly Dictionary<Text, int> BaseFont;

		private const string NoLineStart = "、。，．,.!?！？…‥・ー）)]」』】〕〉》”’ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ～";

		private const string NoLineEnd = "（([「『【〔〈《“‘";

		private static void FitValues(Transform profile)
		{
			//IL_0020: Expected Obj, but got I4
			//IL_0029: Expected Obj, but got I4
			//IL_00e8: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ed: Expected Obj, but got Unknown
			Text[] componentsInChildren = profile.GetComponentsInChildren<Text>(includeInactive: true);
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj < componentsInChildren.Length)
			{
				string name = componentsInChildren[obj2].name;
				int num = Array.IndexOf((object[])ValueNames, (object)name);
				if (num >= 0)
				{
					FitOneLine component = componentsInChildren[obj2].GetComponent<FitOneLine>();
					if (component == null)
					{
						FitOneLine fitOneLine = FitOneLine.Add(componentsInChildren[obj2], 16);
					}
				}
				obj2++;
				obj = obj2;
			}
		}

		public unsafe static void Apply(Transform profile)
		{
			//IL_0c20: Expected I, but got Obj
			//IL_0ba9: Expected Obj, but got I4
			//IL_0cb8: Expected Obj, but got I4
			//IL_0c81: Expected I4, but got Obj
			//IL_0c8b: Expected I4, but got Obj
			//IL_0c99: Expected I, but got Obj
			//IL_010b: Expected I4, but got Obj
			//IL_0161: Expected I, but got Obj
			//IL_033f: Expected I4, but got Obj
			//IL_034d: Expected I, but got Obj
			//IL_022f: Expected F4, but got I
			//IL_0252: Expected F4, but got I
			//IL_0198: Expected I, but got Obj
			//IL_0282: Expected F4, but got I
			//IL_029a: Expected Obj, but got I
			//IL_07a4: Expected I, but got Obj
			//IL_07ac: Expected I4, but got Obj
			//IL_07ba: Expected I, but got Obj
			//IL_02b8: Expected F4, but got I
			//IL_02d1: Expected Obj, but got I
			//IL_07ec: Expected I4, but got Obj
			//IL_03da: Expected I4, but got Obj
			//IL_03e8: Expected I, but got Obj
			//IL_0d33: Expected I4, but got Obj
			//IL_0d3d: Expected I4, but got Obj
			//IL_0d54: Expected I, but got Obj
			//IL_0d6b: Expected I, but got Obj
			//IL_042b: Expected I4, but got Obj
			//IL_062a: Expected Obj, but got Ref
			//IL_063d: Expected I4, but got Obj
			//IL_0653: Expected Obj, but got Ref
			//IL_0d82: Expected I4, but got Obj
			//IL_0d8c: Expected I4, but got Obj
			//IL_0864: Expected Obj, but got I
			//IL_06b0: Expected I4, but got Obj
			//IL_06bb: Expected I, but got Obj
			//IL_0482: Expected I4, but got Obj
			//IL_0482: Expected Obj, but got I4
			//IL_0494: Expected I, but got Obj
			//IL_04b9: Expected I, but got Obj
			//IL_0cca: Expected Obj, but got I
			//IL_04d7: Expected I, but got Obj
			//IL_04e7: Expected Obj, but got I
			//IL_0e13: Expected I4, but got Obj
			//IL_0e1d: Expected I4, but got Obj
			//IL_0bd4: Expected I4, but got Obj
			//IL_0717: Expected I4, but got Obj
			//IL_0725: Expected I, but got Obj
			//IL_0539: Expected Obj, but got I
			//IL_09d7: Expected Obj, but got I4
			//IL_0dda: Expected Obj, but got I
			//IL_09ec: Expected Obj, but got I
			//IL_08bd: Expected I, but got Obj
			//IL_08e8: Expected I, but got Obj
			//IL_078b: Expected I, but got Obj
			//IL_05fa: Expected I, but got Obj
			//IL_0a4a: Expected I4, but got Obj
			//IL_0a58: Expected I, but got Obj
			//IL_0920: Expected I, but got Obj
			//IL_0b71: Expected I4, but got Obj
			//IL_0b7f: Expected I, but got Obj
			//IL_0a7d: Expected I4, but got Obj
			//IL_0a8b: Expected I, but got Obj
			//IL_094b: Expected I, but got Obj
			//IL_0983: Expected I, but got Obj
			//IL_09a4: Expected I, but got Obj
			if (!(profile != null))
			{
				return;
			}
			FertilityCycle.ApplyToProfile(profile);
			bool flag = (object)profile == null;
			bool flag2 = false;
			nint num = unchecked((nint)null);
			bool flag7 = default;
			PlayerData playerData2;
			nint num7;
			if (!flag)
			{
				Text[] componentsInChildren = profile.GetComponentsInChildren<Text>(includeInactive: true);
				bool flag3 = componentsInChildren == null;
				bool flag4 = false;
				bool flag5 = true;
				nint num2 = 0;
				bool flag6 = false;
				flag7 = false;
				flag2 = true;
				num = 0;
				if (!flag3)
				{
					IntPtr intPtr = default;
					int num10 = default;
					while (true)
					{
						if ((flag6 ? 1 : 0) < componentsInChildren.Length)
						{
							bool flag8 = (object)componentsInChildren[flag4 ? 1u : 0u] == null;
							flag7 = flag4;
							flag2 = flag5;
							num = num2;
							if (flag8)
							{
								break;
							}
							string name = componentsInChildren[flag4 ? 1u : 0u].name;
							int num3 = Array.IndexOf((object[])ValueNames, (object)name);
							bool flag9 = num3 < 0;
							flag5 = (byte)(int)name != 0;
							num2 = 0;
							if (!flag9)
							{
								FitOneLine component = componentsInChildren[flag4 ? 1u : 0u].GetComponent<FitOneLine>();
								bool flag10 = component == null;
								bool flag11 = !flag10;
								flag5 = false;
								num2 = unchecked((nint)null);
								if (!flag11)
								{
									FitOneLine fitOneLine = FitOneLine.Add(componentsInChildren[flag4 ? 1u : 0u], 16);
									flag5 = true;
									num2 = unchecked((nint)null);
								}
							}
							flag4 = (byte)((flag4 ? 1u : 0u) + 1u) != 0;
							flag6 = flag4;
							continue;
						}
						bool flag12;
						int num5;
						PlayerData playerData;
						if (!(DataManager.instance != null))
						{
							flag12 = false;
						}
						else
						{
							flag7 = (byte)(int)DataManager.instance != 0;
							bool flag13 = (byte)(int)(~DataManager.instance) != 0;
							flag2 = false;
							num = unchecked((nint)null);
							if (flag13)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdi_v10 (System.Boolean)+28]");
							flag12 = false;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdi_v10 (System.Boolean)+28]");
							if ((int)(~(nint)0) == 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1223 @ rdi_v22 (System.Boolean)+78]");
								int affectionLevel = MassageState.GetAffectionLevel(0f);
								bool flag14 = affectionLevel < 1;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1223 @ rdi_v22 (System.Boolean)+78]");
								float num4 = 0f;
								if (!flag14)
								{
									bool flag15 = affectionLevel <= 5;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1223 @ rdi_v22 (System.Boolean)+78]");
									num4 = 0f;
									num5 = affectionLevel;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdi_v10 (System.Boolean)+28]");
									playerData = (PlayerData)0;
									if (!flag15)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1223 @ rdi_v22 (System.Boolean)+78]");
										num4 = 0f;
										num5 = 5;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdi_v10 (System.Boolean)+28]");
										playerData = (PlayerData)0;
									}
									goto IL_02e4;
								}
							}
						}
						num5 = 1;
						playerData = (PlayerData)flag12;
						goto IL_02e4;
						IL_02e4:
						ApplyThoughts(profile, playerData, num5);
						Transform transform = FindArin(profile);
						if (!(transform != null))
						{
							return;
						}
						bool flag16 = (object)transform == null;
						flag7 = (byte)(int)playerData != 0;
						flag2 = false;
						num = unchecked((nint)null);
						if (flag16)
						{
							break;
						}
						ArinBlinkControllerSC component2 = transform.GetComponent<ArinBlinkControllerSC>();
						Image image = Lv5Image(transform);
						nint num11;
						if (num5 >= 5)
						{
							if (component2 != null)
							{
								bool flag17 = (object)component2 == null;
								flag7 = (byte)(int)playerData != 0;
								flag2 = false;
								num = unchecked((nint)null);
								if (flag17)
								{
									break;
								}
								component2.enabled = false;
							}
							IEnumerator enumerator = transform.GetEnumerator();
							while (true)
							{
								if (intPtr != (IntPtr)0)
								{
									Text[] componentsInChildren2 = ((Component)null).GetComponentsInChildren<Text>((byte)(int)typeof(IEnumerator) != 0);
									if (componentsInChildren2 == null)
									{
										break;
									}
									bool flag18 = intPtr == (IntPtr)0;
									Component component3 = null;
									if (!flag18)
									{
										PlayerData componentsInChildren3 = (PlayerData)(object)((Component)1).GetComponentsInChildren<Text>((byte)(int)typeof(IEnumerator) != 0);
										nint num6 = (nint)typeof(Transform);
										bool flag19 = componentsInChildren3 == null;
										playerData2 = componentsInChildren3;
										num7 = (nint)typeof(Transform);
										num = intPtr;
										UnityEngine.Object obj;
										if (flag19)
										{
											obj = (UnityEngine.Object)num7;
											throw new NullReferenceException();
										}
										num = (nint)componentsInChildren3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v682 @ rdx_v67 (Il2CppClass<UnityEngine.Transform>)+130]");
										object obj2 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1055 @ r8_v8 (Il2CppMethodInfo)+130]");
										nint num8 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v682 @ rdx_v67 (Il2CppClass<UnityEngine.Transform>)+130]");
										bool flag20 = num8 < 0;
										playerData2 = componentsInChildren3;
										obj = (UnityEngine.Object)(object)typeof(Transform);
										if (!flag20)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1055 @ r8_v8 (Il2CppMethodInfo)+C8]");
											object obj3 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1058 @ rax_v125+FFFFFFF8+v1057 @ rax_v124*8]");
											bool flag21 = 0 != (nint)typeof(Transform);
											playerData2 = componentsInChildren3;
											obj = (UnityEngine.Object)(object)typeof(Transform);
											if (!flag21)
											{
												GameObject gameObject = ((Component)(object)componentsInChildren3).gameObject;
												bool flag22 = (object)image == null;
												playerData2 = componentsInChildren3;
												obj = null;
												if (!flag22)
												{
													Transform transform2 = image.transform;
													bool active = (UnityEngine.Object)(object)componentsInChildren3 == transform2;
													bool flag23 = (object)gameObject == null;
													playerData2 = componentsInChildren3;
													obj = transform2;
													num = unchecked((nint)null);
													if (!flag23)
													{
														gameObject.SetActive(active);
														playerData = componentsInChildren3;
														continue;
													}
													throw new NullReferenceException();
												}
												throw new NullReferenceException();
											}
										}
										Text[] componentsInChildren4 = ((Component)(object)playerData2).GetComponentsInChildren<Text>((byte)(int)obj != 0);
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							object obj4 = (object)(&intPtr);
							Text[] componentsInChildren5 = ((Component)obj4).GetComponentsInChildren<Text>((byte)(int)typeof(IDisposable) != 0);
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
							object obj5 = (object)(&intPtr);
							obj5 = componentsInChildren5;
							if (componentsInChildren5 != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							}
							int num9 = ArinStandingLook.SeasonOutfit();
							string text = num10.ToString();
							string path = "ProfileArin/lv5_" + text;
							Sprite sprite = Resources.Load<Sprite>(path);
							bool flag24 = (object)image == null;
							flag7 = (byte)(int)playerData != 0;
							flag2 = false;
							num = unchecked((nint)null);
							if (flag24)
							{
								break;
							}
							image.sprite = sprite;
							GameObject gameObject2 = image.gameObject;
							bool active2 = image.sprite != null;
							bool flag25 = (object)gameObject2 == null;
							flag7 = (byte)(int)gameObject2 != 0;
							flag2 = false;
							num = unchecked((nint)null);
							if (flag25)
							{
								break;
							}
							gameObject2.SetActive(active2);
							if (!(image.sprite == null))
							{
								return;
							}
							Debug.LogWarning("[ProfileArinLook] Resources/ProfileArin/lv5_N.png missing, showing level 4 instead");
							num5 = 4;
							playerData = (PlayerData)(object)gameObject2;
							num11 = unchecked((nint)null);
						}
						else
						{
							bool flag26 = (object)image == null;
							num11 = unchecked((nint)null);
							flag7 = (byte)(int)playerData != 0;
							flag2 = false;
							num = unchecked((nint)null);
							if (flag26)
							{
								break;
							}
						}
						GameObject gameObject3 = image.gameObject;
						bool flag27 = (object)gameObject3 == null;
						flag7 = (byte)(int)playerData != 0;
						flag2 = false;
						num = num11;
						if (flag27)
						{
							break;
						}
						gameObject3.SetActive(value: false);
						flag7 = (byte)(int)UsualLayers != 0;
						bool flag28 = (byte)(int)(~UsualLayers) != 0;
						bool flag29 = false;
						bool flag30 = false;
						nint num12 = unchecked((nint)null);
						bool flag31 = false;
						flag2 = false;
						num = unchecked((nint)null);
						if (flag28)
						{
							break;
						}
						while (true)
						{
							bool flag32 = flag30;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdi_v10 (System.Boolean)+18]");
							if ((nint)(flag32 ? 1 : 0) < (nint)0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdi_v10 (System.Boolean)+20+v931 @ rax_v49 (System.Boolean)*8]");
								SetActive(transform, (string)0, on: true);
								flag31 = (byte)((flag29 ? 1u : 0u) + 1u) != 0;
								flag29 = flag31;
								flag30 = flag31;
								num12 = 1;
								continue;
							}
							break;
						}
						flag7 = (byte)(int)OffLayers != 0;
						bool flag33 = (byte)(int)(~OffLayers) != 0;
						flag2 = flag30;
						num = num12;
						bool flag34 = false;
						flag29 = false;
						bool flag35 = false;
						if (flag33)
						{
							break;
						}
						while (true)
						{
							bool flag36 = flag35;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdi_v10 (System.Boolean)+18]");
							if ((nint)(flag36 ? 1 : 0) < (nint)0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdi_v10 (System.Boolean)+20+v369 @ rbx_v12 (System.Boolean)*8]");
								Transform transform3 = transform.Find((string)0);
								bool flag37 = transform3 != null;
								bool flag38 = !flag37;
								num12 = unchecked((nint)null);
								if (!flag38)
								{
									bool flag39 = (object)transform3 == null;
									flag2 = false;
									num = unchecked((nint)null);
									if (flag39)
									{
										break;
									}
									GameObject gameObject4 = transform3.gameObject;
									bool flag40 = (object)gameObject4 == null;
									flag2 = false;
									num = unchecked((nint)null);
									if (flag40)
									{
										break;
									}
									bool activeSelf = gameObject4.activeSelf;
									bool flag41 = !activeSelf;
									num12 = unchecked((nint)null);
									if (!flag41)
									{
										GameObject gameObject5 = transform3.gameObject;
										bool flag42 = (object)gameObject5 == null;
										flag2 = false;
										num = unchecked((nint)null);
										if (flag42)
										{
											break;
										}
										gameObject5.SetActive(value: false);
										num12 = unchecked((nint)null);
									}
								}
								flag34 = (byte)((flag29 ? 1u : 0u) + 1u) != 0;
								flag35 = flag34;
								continue;
							}
							flag2 = (byte)(int)Faces != 0;
							bool flag43 = (byte)(int)(~Faces) != 0;
							num = num12;
							if (flag43)
							{
								break;
							}
							object obj6 = num5 - 1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v404 @ rdx_v11 (System.Boolean)+20+v899 @ rbx_v14*8]");
							object obj7 = 0;
							ArinController arinController = UnityEngine.Object.FindFirstObjectByType<ArinController>(FindObjectsInactive.Include);
							if (arinController != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v404 @ rdx_v11 (System.Boolean)+20+v899 @ rbx_v14*8]");
								bool flag44 = (nint)0 == 0;
								flag7 = (byte)(int)arinController != 0;
								flag2 = false;
								num = unchecked((nint)null);
								if (flag44)
								{
									break;
								}
								bool flag45 = (object)arinController == null;
								flag7 = (byte)(int)arinController != 0;
								flag2 = false;
								num = unchecked((nint)null);
								if (flag45)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v95 @ rbx_v15+20]");
								Sprite eyebrowSprite = arinController.GetEyebrowSprite(0);
								SetSprite(transform, "Eyebrow", eyebrowSprite);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v95 @ rbx_v15+24]");
								Sprite eyeSprite = arinController.GetEyeSprite(0);
								SetSprite(transform, "Eye", eyeSprite);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v95 @ rbx_v15+28]");
								Sprite mouthSprite = arinController.GetMouthSprite(0);
								SetSprite(transform, "Mouth", mouthSprite);
							}
							if (component2 != null)
							{
								bool flag46 = (object)component2 == null;
								flag7 = (byte)(int)arinController != 0;
								flag2 = false;
								num = unchecked((nint)null);
								if (flag46)
								{
									break;
								}
								component2.enabled = true;
							}
							return;
						}
						break;
					}
				}
			}
			playerData2 = (PlayerData)flag7;
			num7 = (flag2 ? 1 : 0);
			throw new NullReferenceException();
		}

		private static void ApplyThoughts(Transform profile, PlayerData p, int level)
		{
			string route;
			if (p == null)
			{
				route = "";
			}
			else if (p.smChoice == 1)
			{
				route = "s";
			}
			else
			{
				bool flag = p.smChoice != 2;
				route = "";
				if (!flag)
				{
					route = "m";
				}
			}
			Transform transform = profile.Find("BG");
			bool flag2 = (object)transform == null;
			UnityEngine.Object obj = null;
			if (!flag2)
			{
				bool flag3 = (object)transform.GetType() != typeof(RectTransform);
				obj = null;
				if (!flag3)
				{
					obj = transform;
				}
			}
			int num = 0;
			Transform transform2 = profile;
			PlayerData playerData = p;
			object obj6 = default;
			object obj7 = default;
			object obj8 = default;
			object obj12 = default;
			Vector2 vector = default;
			while (true)
			{
				string[] langObjects = LangObjects;
				if (num >= langObjects.Length)
				{
					return;
				}
				string[] langObjects2 = LangObjects;
				Transform transform3 = transform2.Find(langObjects2[num]);
				if (transform3 != null)
				{
					Transform transform4 = transform3.Find("Player");
					bool flag4 = (object)transform4 == null;
					UnityEngine.Object obj2 = null;
					if (!flag4)
					{
						bool flag5 = (object)transform4.GetType() != typeof(RectTransform);
						obj2 = null;
						if (!flag5)
						{
							obj2 = transform4;
						}
					}
					Transform transform5 = transform3.Find("Player_");
					bool flag6 = (object)transform5 == null;
					playerData = null;
					if (!flag6)
					{
						bool flag7 = (object)transform5.GetType() != typeof(RectTransform);
						playerData = null;
						if (!flag7)
						{
							playerData = (PlayerData)(object)transform5;
						}
					}
					Text text;
					if ((UnityEngine.Object)(object)playerData != null)
					{
						Text component = ((Component)(object)playerData).GetComponent<Text>();
						text = component;
					}
					else
					{
						text = null;
					}
					if (obj2 != null && text != null)
					{
						Transform transform6 = transform3.Find("Reputation");
						bool flag8 = (object)transform6 == null;
						UnityEngine.Object obj3 = null;
						if (!flag8)
						{
							bool flag9 = (object)transform6.GetType() != typeof(RectTransform);
							obj3 = null;
							if (!flag9)
							{
								obj3 = transform6;
							}
						}
						Transform transform7 = transform3.Find("Reputation_");
						bool flag10 = (object)transform7 == null;
						UnityEngine.Object obj4 = null;
						if (!flag10)
						{
							bool flag11 = (object)transform7.GetType() != typeof(RectTransform);
							obj4 = null;
							if (!flag11)
							{
								obj4 = transform7;
							}
						}
						if (obj3 != null && obj4 != null)
						{
							GameObject gameObject = ((Component)obj3).gameObject;
							if (gameObject.activeSelf)
							{
								Vector2 anchoredPosition = ((RectTransform)obj4).anchoredPosition;
								Vector2 sizeDelta = ((RectTransform)obj4).sizeDelta;
								Vector2 pivot = ((RectTransform)obj4).pivot;
								Vector2 anchoredPosition2 = ((RectTransform)(object)playerData).anchoredPosition;
								Vector2 sizeDelta2 = ((RectTransform)(object)playerData).sizeDelta;
								Vector2 pivot2 = ((RectTransform)(object)playerData).pivot;
								object obj5 = obj6 * obj7;
								float num2 = (float)obj8 - (float)obj5;
								if (obj != null)
								{
									Vector2 anchoredPosition3 = ((RectTransform)obj).anchoredPosition;
									Vector2 sizeDelta3 = ((RectTransform)obj).sizeDelta;
									Vector2 pivot3 = ((RectTransform)obj).pivot;
									bool flag12 = (object)transform3.GetType() != typeof(RectTransform);
									Transform transform8 = null;
									if (!flag12)
									{
										transform8 = transform3;
									}
									if ((object)transform8 == null)
									{
										break;
									}
									bool flag13 = (object)transform3.GetType() != typeof(RectTransform);
									RectTransform rectTransform = null;
									if (!flag13)
									{
										rectTransform = (RectTransform)transform3;
									}
									Vector2 anchoredPosition4 = rectTransform.anchoredPosition;
									object obj9 = obj6 * obj7;
									object obj10 = obj8 - obj9;
									object obj11 = obj10 - obj12;
									num2 = (float)obj11 + 40f;
								}
								Vector2 anchoredPosition5 = ((RectTransform)obj3).anchoredPosition;
								((RectTransform)obj2).anchoredPosition = vector;
								Vector2 sizeDelta4 = ((RectTransform)(object)playerData).sizeDelta;
								((RectTransform)(object)playerData).sizeDelta = vector;
								Vector2 anchoredPosition6 = ((RectTransform)(object)playerData).anchoredPosition;
								Vector2 sizeDelta5 = ((RectTransform)(object)playerData).sizeDelta;
								Vector2 pivot4 = ((RectTransform)(object)playerData).pivot;
								object obj13 = obj12 * obj6;
								float num3 = (float)obj13 + num2;
								((RectTransform)(object)playerData).anchoredPosition = vector;
								GameObject gameObject2 = ((Component)obj3).gameObject;
								gameObject2.SetActive(value: false);
								GameObject gameObject3 = ((Component)obj4).gameObject;
								gameObject3.SetActive(value: false);
							}
						}
						string content = ThoughtsText(level, route, num);
						FillThoughts(text, content);
					}
				}
				num++;
				transform2 = profile;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			throw new IndexOutOfRangeException();
		}

		private unsafe static void FillThoughts(Text text, string content)
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0176: Invalid comparison between I4 and VT
			//IL_01c6: Expected VT, but got I
			//IL_04c5: Expected Obj, but got I4
			//IL_04ee: Expected I4, but got Obj
			//IL_028d: Expected VT, but got Ref
			//IL_0296: Expected Obj, but got I4
			//IL_02ea: Expected Obj, but got I
			//IL_0304: Invalid comparison between VT and F4
			//IL_047a: Invalid comparison between VT and F4
			//IL_04fb: Invalid comparison between VT and F4
			//IL_04a4: Invalid comparison between VT and F4
			//IL_0391: Expected Obj, but got Ref
			object obj2 = default;
			object obj = (object)(&obj2);
			_ = 0;
			ref int value = ref System.Runtime.CompilerServices.Unsafe.As<object, int>(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 160));
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm2,8\"");
			if (!BaseFont.TryGetValue(null, out value))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
				int fontSize = ((Text)null).fontSize;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
				((Dictionary<object, int>)(object)BaseFont)[(object)null] = fontSize;
			}
			Text text2 = default;
			text2.supportRichText = true;
			text2.resizeTextForBestFit = false;
			text2.horizontalOverflow = HorizontalWrapMode.Wrap;
			text2.verticalOverflow = VerticalWrapMode.Truncate;
			int num = content.IndexOf('\n');
			if (num >= 0)
			{
				string text3 = content.Substring(0, num);
				int startIndex = num + 1;
				string text4 = content.Substring(startIndex);
				string text5 = text4.TrimStart('\n');
			}
			RectTransform rectTransform = text2.rectTransform;
			Rect rect = rectTransform.rect;
			Vector2 vector = default;
			bool flag = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)0) < System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref vector);
			Vector2 vector2 = vector;
			if (!flag)
			{
				RectTransform rectTransform2 = text2.rectTransform;
				Vector2 sizeDelta = rectTransform2.sizeDelta;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+BC]");
				vector2 = (Vector2)0;
			}
			TextGenerator textGenerator = new TextGenerator();
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+A0]");
			int num2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+A0]");
			if ((nint)0 < (nint)18)
			{
				num2 = 18;
			}
			string text6 = null;
			int fontSize2 = 18;
			int num3 = 18;
			TextGenerator gen = default;
			string title = default;
			string quote = default;
			bool flag2;
			string text10 = default;
			do
			{
				object obj3 = num2 + num3;
				object obj4 = obj3 >> 31;
				object obj5 = obj3 - obj4;
				int num4 = obj5 >> 1;
				string text7 = Build(num4);
				FontStyle fontStyle = text2.fontStyle;
				TextGenerationSettings generationSettings = text2.GetGenerationSettings(vector);
				_ = generationSettings.verticalOverflow;
				_ = 1;
				_ = 1;
				_ = generationSettings.alignByGeometry;
				_ = 0;
				TextGenerationSettings settings = (TextGenerationSettings)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj2, 32));
				obj = 1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v830 @ rax_v35 (UnityEngine.TextGenerationSettings)+10]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-68]");
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1-78]");
				_ = 0;
				_ = generationSettings.font;
				_ = generationSettings.pivot;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rbp_v1+B8]");
				float preferredHeight = ((TextGenerator)0).GetPreferredHeight(text7, settings);
				int num5 = num4 - 1;
				if (vector2 >= (object)preferredHeight)
				{
					text6 = text7;
				}
				if (vector2 >= (object)preferredHeight)
				{
					num5 = num2;
				}
				if (vector2 >= (object)preferredHeight)
				{
					fontSize2 = num4;
				}
				int num6 = num4 + 1;
				if (vector2 >= (object)preferredHeight)
				{
					num3 = num6;
				}
				flag2 = num3 <= num5;
				num2 = num5;
				string Build(int size)
				{
					FontStyle style = default;
					float width = default;
					string text9 = Wrap(gen, text10, title, size, style, width);
					string text11;
					if (quote != null)
					{
						if ((object)text10 == null)
						{
							return (string)(object)new NullReferenceException();
						}
						FontStyle fontStyle2 = text10.fontStyle;
						text10 = Wrap(gen, text10, quote, size, style, width);
						text11 = "\n\n" + text10;
					}
					else
					{
						text11 = "";
					}
					return "<b>" + text9 + "</b>" + text11;
				}
			}
			while (flag2);
			if (text6 == null)
			{
				string text8 = Build(18);
				object obj6 = (object)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj2, 184));
				_ = 18;
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				Transform transform = text2.transform;
				Transform parent = transform.parent;
				string name = parent.name;
				object arg = default;
				string message = $"[ProfileArinLook] Thoughts text is too long for the box even at {arg}pt ({name}); the end is cut off.";
				Debug.LogWarning(message);
				text6 = text8;
			}
			text2.fontSize = fontSize2;
			text2.text = text6;
		}

		private unsafe static TextGenerationSettings Settings(Text text, int size, FontStyle style, bool rich)
		{
			//IL_0005: Expected native int or pointer, but got VT
			//IL_0019: Expected native int or pointer, but got VT
			//IL_0027: Expected native int or pointer, but got VT
			//IL_0035: Expected native int or pointer, but got VT
			//IL_0048: Expected VT, but got I4
			//IL_0043: Expected native int or pointer, but got VT
			//IL_014f: Expected VT, but got Obj
			//IL_0083: Expected native int or pointer, but got VT
			//IL_00a2: Expected native int or pointer, but got VT
			//IL_00b4: Expected native int or pointer, but got VT
			//IL_00c6: Expected native int or pointer, but got VT
			//IL_00d8: Expected native int or pointer, but got VT
			//IL_00e5: Expected native int or pointer, but got VT
			//IL_00f2: Expected native int or pointer, but got VT
			//IL_00ff: Expected native int or pointer, but got VT
			//IL_010d: Expected native int or pointer, but got VT
			//IL_011b: Expected native int or pointer, but got VT
			//IL_0129: Expected native int or pointer, but got VT
			//IL_0137: Expected native int or pointer, but got VT
			TextGenerationSettings textGenerationSettings = default;
			System.Runtime.CompilerServices.Unsafe.Write(&((TextGenerationSettings*)(nint)textGenerationSettings)->font, null);
			_ = 0;
			((TextGenerationSettings*)(nint)textGenerationSettings)->richText = false;
			((TextGenerationSettings*)(nint)textGenerationSettings)->alignByGeometry = false;
			((TextGenerationSettings*)(nint)textGenerationSettings)->verticalOverflow = VerticalWrapMode.Truncate;
			((TextGenerationSettings*)(nint)textGenerationSettings)->pivot = (Vector2)0;
			if ((object)text != null)
			{
				Vector2 extents = default;
				TextGenerationSettings generationSettings = text.GetGenerationSettings(extents);
				System.Runtime.CompilerServices.Unsafe.Write(&((TextGenerationSettings*)(nint)textGenerationSettings)->font, generationSettings.font);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v40 @ rax_v2 (UnityEngine.TextGenerationSettings)+10]");
				_ = 0;
				((TextGenerationSettings*)(nint)textGenerationSettings)->richText = generationSettings.richText;
				((TextGenerationSettings*)(nint)textGenerationSettings)->alignByGeometry = generationSettings.alignByGeometry;
				((TextGenerationSettings*)(nint)textGenerationSettings)->verticalOverflow = generationSettings.verticalOverflow;
				((TextGenerationSettings*)(nint)textGenerationSettings)->pivot = generationSettings.pivot;
				bool richText = default;
				((TextGenerationSettings*)(nint)textGenerationSettings)->richText = richText;
				((TextGenerationSettings*)(nint)textGenerationSettings)->fontSize = size;
				((TextGenerationSettings*)(nint)textGenerationSettings)->fontStyle = style;
				((TextGenerationSettings*)(nint)textGenerationSettings)->resizeTextForBestFit = false;
				((TextGenerationSettings*)(nint)textGenerationSettings)->horizontalOverflow = HorizontalWrapMode.Overflow;
				((TextGenerationSettings*)(nint)textGenerationSettings)->verticalOverflow = VerticalWrapMode.Overflow;
				((TextGenerationSettings*)(nint)textGenerationSettings)->scaleFactor = 1f;
				return textGenerationSettings;
			}
			NullReferenceException ex = new NullReferenceException();
			return (TextGenerationSettings)ex;
		}

		private unsafe static float MeasureHeight(TextGenerator gen, Text text, string s, int size)
		{
			//IL_0056: Expected VT, but got Ref
			if ((object)text != null)
			{
				FontStyle fontStyle = text.fontStyle;
				Vector2 extents = default;
				TextGenerationSettings generationSettings = text.GetGenerationSettings(extents);
				object obj = default;
				if (gen != null)
				{
					return gen.GetPreferredHeight(s, (TextGenerationSettings)(&obj));
				}
			}
			throw new NullReferenceException();
		}

		private static bool IsCjk(char c)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_003c: Expected Obj, but got I4
			//IL_006a: Expected Obj, but got I4
			//IL_00cd: Expected Obj, but got I4
			object obj = c - 12288;
			if ((nint)obj > 255)
			{
				object obj2 = c - 13312;
				if ((nint)obj2 > 27647)
				{
					object obj3 = 1792 + c;
					if ((nint)obj3 > 511)
					{
						if (c < '\uff00')
						{
							return false;
						}
						bool flag = c < '\uffef';
						object obj4 = c - 65519;
						bool flag2 = obj4 == null;
						return flag | flag2;
					}
				}
			}
			return true;
		}

		private unsafe static string Wrap(TextGenerator gen, Text text, string s, int size, FontStyle style, float width)
		{
			//IL_0980: Invalid comparison between VT and I4
			//IL_0579: Invalid comparison between VT and I4
			//IL_00f1: Invalid comparison between VT and I4
			//IL_0596: Expected Obj, but got VT
			//IL_05cd: Invalid comparison between VT and I4
			//IL_04d0: Expected Obj, but got VT
			//IL_0177: Invalid comparison between VT and I4
			//IL_05ef: Expected Obj, but got VT
			//IL_02e0: Invalid comparison between VT and I4
			//IL_0684: Expected F4, but got I4
			//IL_068d: Expected F4, but got I4
			//IL_0447: Expected Obj, but got VT
			//IL_0380: Invalid comparison between VT and I4
			//IL_0301: Expected Obj, but got VT
			//IL_0475: Invalid comparison between VT and I4
			//IL_0496: Expected Obj, but got VT
			//IL_03c7: Invalid comparison between VT and I4
			//IL_03ee: Invalid comparison between VT and I4
			//IL_040b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0410: Expected I4, but got Unknown
			//IL_041d: Expected Obj, but got VT
			//IL_0270: Invalid comparison between VT and I4
			//IL_0739: Invalid comparison between F4 and Obj
			//IL_0291: Expected Obj, but got VT
			//IL_09b3: Expected F4, but got I4
			//IL_0434: Expected Obj, but got VT
			//IL_07c9: Expected F4, but got I4
			List<string> list = new List<string>();
			StringBuilder stringBuilder = new StringBuilder();
			bool flag = s == null;
			int num = 0;
			int num2 = 0;
			if (!flag)
			{
				_003C_003Ec__DisplayClass20_0 CS_0024_003C_003E8__locals36 = default;
				object obj = default;
				List<string> list2 = default;
				object obj2 = default;
				object obj3 = default;
				Vector2 extents = default;
				List<object>.Enumerator enumerator = default;
				string text3 = default;
				object obj4 = default;
				object obj5 = default;
				object obj6 = default;
				while (true)
				{
					char c;
					if (num2 < s.Length)
					{
						c = s[num];
						if (c != ' ')
						{
							if ("、。，．,.!?！？…‥・ー）)]」』】〕〉》”’ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ～" == null)
							{
								break;
							}
							int num3 = "、。，．,.!?！？…‥・ー）)]」』】〕〉》”’ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ～".IndexOf(c);
							if (num3 >= 0)
							{
								if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18128F4C0");
								if ((nint)obj <= 0)
								{
									if (list2 == null)
									{
										break;
									}
									if (list2._size <= 0)
									{
										goto IL_0320;
									}
								}
								if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
								{
									break;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18128F4C0");
								if (obj2 == null)
								{
									if (list2 == null)
									{
										break;
									}
									int index = list2._size - 1;
									string text2 = list2[index];
									if (text2 != " ")
									{
										if (list2 == null)
										{
											break;
										}
										int index2 = list2._size - 1;
										string value = list2[index2];
										if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
										{
											break;
										}
										StringBuilder stringBuilder2 = ((StringBuilder)CS_0024_003C_003E8__locals36).Append(value);
										if (list2 == null)
										{
											break;
										}
										int index3 = list2._size - 1;
										list2.RemoveAt(index3);
									}
								}
								goto IL_02d7;
							}
							goto IL_0320;
						}
						Flush();
						if (list2 == null)
						{
							break;
						}
						list2.Add(" ");
						num++;
						num2 = num;
						continue;
					}
					if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18128F4C0");
					if ((nint)obj3 > 0)
					{
						if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
						{
							break;
						}
						string item = ((string)CS_0024_003C_003E8__locals36).ToString();
						if (list2 == null)
						{
							break;
						}
						list2.Add(item);
						if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
						{
							break;
						}
						((StringBuilder)CS_0024_003C_003E8__locals36).Length = 0;
					}
					if ((object)text == null)
					{
						break;
					}
					TextGenerationSettings generationSettings = text.GetGenerationSettings(extents);
					Dictionary<string, float> dictionary = new Dictionary<string, float>();
					StringBuilder stringBuilder3 = new StringBuilder();
					StringBuilder stringBuilder4 = new StringBuilder();
					if (list2 == null)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					float num4 = 0f;
					float num5 = 0f;
					while (enumerator.MoveNext())
					{
						float num6;
						if (text3 != " ")
						{
							num6 = W(text3);
							if (stringBuilder4 != null)
							{
								int length = stringBuilder4.Length;
								if (length > 0)
								{
									float num7 = num4 + num5;
									float num8 = num7 + num6;
									if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num8) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4))
									{
										if (stringBuilder3 != null)
										{
											StringBuilder stringBuilder5 = stringBuilder3.Append(stringBuilder4);
											if (stringBuilder5 != null)
											{
												StringBuilder stringBuilder6 = stringBuilder5.Append('\n');
												stringBuilder4.Length = 0;
												num5 = 0f;
												goto IL_09aa;
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
								}
								if (num4 > 0f)
								{
									StringBuilder stringBuilder7 = stringBuilder4.Append(' ');
									num5 += num4;
									goto IL_09aa;
								}
								goto IL_09b8;
							}
							throw new NullReferenceException();
						}
						if (stringBuilder4 != null)
						{
							int length2 = stringBuilder4.Length;
							if (length2 > 0)
							{
								float num9 = W(" ");
								num4 += num9;
							}
							continue;
						}
						throw new NullReferenceException();
						IL_09aa:
						num4 = 0f;
						goto IL_09b8;
						IL_09b8:
						StringBuilder stringBuilder8 = stringBuilder4.Append(text3);
						num5 += num6;
					}
					((List<string>.Enumerator*)(&enumerator))->Dispose();
					if (stringBuilder3 == null)
					{
						break;
					}
					StringBuilder stringBuilder9 = stringBuilder3.Append(stringBuilder4);
					return stringBuilder3.ToString();
					IL_095c:
					StringBuilder sb;
					if (!AllOpen(sb))
					{
						Flush();
					}
					goto IL_02d7;
					IL_02d7:
					if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
					{
						break;
					}
					StringBuilder stringBuilder10 = ((StringBuilder)CS_0024_003C_003E8__locals36).Append(c);
					num++;
					num2 = num;
					continue;
					IL_0320:
					if ("（([「『【〔〈《“‘" == null)
					{
						break;
					}
					int num10 = "（([「『【〔〈《“‘".IndexOf(c);
					if (num10 >= 0)
					{
						sb = (StringBuilder)CS_0024_003C_003E8__locals36;
						goto IL_095c;
					}
					if (!IsCjk(c))
					{
						if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
						{
							break;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18128F4C0");
						if ((nint)obj5 > 0)
						{
							if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18128F4C0");
							if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
							{
								break;
							}
							int index4 = obj6 - 1;
							char c2 = ((StringBuilder)CS_0024_003C_003E8__locals36)[index4];
							if (IsCjk(c2))
							{
								sb = (StringBuilder)CS_0024_003C_003E8__locals36;
								goto IL_095c;
							}
						}
						goto IL_02d7;
					}
					if (!AllOpen((StringBuilder)CS_0024_003C_003E8__locals36))
					{
						Flush();
					}
					if (CS_0024_003C_003E8__locals36 == (_003C_003Ec__DisplayClass20_0)(object)0)
					{
						break;
					}
					StringBuilder stringBuilder11 = ((StringBuilder)CS_0024_003C_003E8__locals36).Append(c);
					Flush();
					num++;
					num2 = num;
					continue;
					int length3;
					string item2;
					void Flush()
					{
						length3 = CS_0024_003C_003E8__locals36.sb.Length;
						if (length3 > 0)
						{
							item2 = CS_0024_003C_003E8__locals36.sb.ToString();
							CS_0024_003C_003E8__locals36.tokens.Add(item2);
							CS_0024_003C_003E8__locals36.sb.Length = 0;
						}
					}
					object obj7;
					object obj8 = default;
					TextGenerationSettings settings;
					TextGenerationSettings settings2;
					float preferredWidth2;
					float value2;
					TextGenerationSettings settings3;
					bool flag2;
					float preferredWidth;
					unsafe float W(string t)
					{
						//IL_0008: Expected Obj, but got Ref
						//IL_0278: Expected F4, but got I
						//IL_01de: Expected VT, but got Ref
						//IL_009e: Expected VT, but got Ref
						//IL_0134: Expected VT, but got Ref
						obj7 = (object)(&obj8);
						_ = 0;
						if (CS_0024_003C_003E8__locals36.widths != null)
						{
							if (CS_0024_003C_003E8__locals36.widths.TryGetValue(t, out System.Runtime.CompilerServices.Unsafe.As<object, float>(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj8, 103))))
							{
								goto IL_026b;
							}
							if (t == " ")
							{
								if (CS_0024_003C_003E8__locals36.gen != null)
								{
									settings = (TextGenerationSettings)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj8, 25));
									_ = CS_0024_003C_003E8__locals36.settings;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+30]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+40]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+50]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+60]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+70]");
									_ = 0;
									preferredWidth = CS_0024_003C_003E8__locals36.gen.GetPreferredWidth("a a", settings);
									if (CS_0024_003C_003E8__locals36.gen != null)
									{
										settings2 = (TextGenerationSettings)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj8, 25));
										_ = CS_0024_003C_003E8__locals36.settings;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+30]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+40]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+50]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+60]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+70]");
										_ = 0;
										preferredWidth2 = CS_0024_003C_003E8__locals36.gen.GetPreferredWidth("aa", settings2);
										value2 = preferredWidth - preferredWidth2;
										goto IL_02ab;
									}
								}
							}
							else if (CS_0024_003C_003E8__locals36.gen != null)
							{
								settings3 = (TextGenerationSettings)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj8, 25));
								_ = CS_0024_003C_003E8__locals36.settings;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+30]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+40]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+50]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+60]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+70]");
								_ = 0;
								preferredWidth2 = CS_0024_003C_003E8__locals36.gen.GetPreferredWidth(t, settings3);
								value2 = preferredWidth2;
								goto IL_02ab;
							}
						}
						goto IL_0278;
						IL_026b:
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+67]");
						return 0f;
						IL_02ab:
						flag2 = CS_0024_003C_003E8__locals36.widths == null;
						preferredWidth = preferredWidth2;
						if (!flag2)
						{
							((Dictionary<object, float>)(object)CS_0024_003C_003E8__locals36.widths)[(object)t] = value2;
							goto IL_026b;
						}
						goto IL_0278;
						IL_0278:
						throw new NullReferenceException();
					}
					void Flush()
					{
						length3 = CS_0024_003C_003E8__locals36.sb.Length;
						if (length3 > 0)
						{
							item2 = CS_0024_003C_003E8__locals36.sb.ToString();
							CS_0024_003C_003E8__locals36.tokens.Add(item2);
							CS_0024_003C_003E8__locals36.sb.Length = 0;
						}
					}
					unsafe float W(string t)
					{
						//IL_0008: Expected Obj, but got Ref
						//IL_0278: Expected F4, but got I
						//IL_01de: Expected VT, but got Ref
						//IL_009e: Expected VT, but got Ref
						//IL_0134: Expected VT, but got Ref
						obj7 = (object)(&obj8);
						_ = 0;
						if (CS_0024_003C_003E8__locals36.widths != null)
						{
							if (CS_0024_003C_003E8__locals36.widths.TryGetValue(t, out System.Runtime.CompilerServices.Unsafe.As<object, float>(ref System.Runtime.CompilerServices.Unsafe.AddByteOffset(ref obj8, 103))))
							{
								goto IL_026b;
							}
							if (t == " ")
							{
								if (CS_0024_003C_003E8__locals36.gen != null)
								{
									settings = (TextGenerationSettings)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj8, 25));
									_ = CS_0024_003C_003E8__locals36.settings;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+30]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+40]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+50]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+60]");
									_ = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+70]");
									_ = 0;
									preferredWidth = CS_0024_003C_003E8__locals36.gen.GetPreferredWidth("a a", settings);
									if (CS_0024_003C_003E8__locals36.gen != null)
									{
										settings2 = (TextGenerationSettings)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj8, 25));
										_ = CS_0024_003C_003E8__locals36.settings;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+30]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+40]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+50]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+60]");
										_ = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+70]");
										_ = 0;
										preferredWidth2 = CS_0024_003C_003E8__locals36.gen.GetPreferredWidth("aa", settings2);
										value2 = preferredWidth - preferredWidth2;
										goto IL_02ab;
									}
								}
							}
							else if (CS_0024_003C_003E8__locals36.gen != null)
							{
								settings3 = (TextGenerationSettings)System.Runtime.CompilerServices.Unsafe.AsPointer(ref System.Runtime.CompilerServices.Unsafe.SubtractByteOffset(ref obj8, 25));
								_ = CS_0024_003C_003E8__locals36.settings;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+30]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+40]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+50]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+60]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [ @ rdx (<>c__DisplayClass20_0&)+70]");
								_ = 0;
								preferredWidth2 = CS_0024_003C_003E8__locals36.gen.GetPreferredWidth(t, settings3);
								value2 = preferredWidth2;
								goto IL_02ab;
							}
						}
						goto IL_0278;
						IL_026b:
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v6 @ rbp_v1+67]");
						return 0f;
						IL_02ab:
						flag2 = CS_0024_003C_003E8__locals36.widths == null;
						preferredWidth = preferredWidth2;
						if (!flag2)
						{
							((Dictionary<object, float>)(object)CS_0024_003C_003E8__locals36.widths)[(object)t] = value2;
							goto IL_026b;
						}
						goto IL_0278;
						IL_0278:
						throw new NullReferenceException();
					}
				}
			}
			throw new NullReferenceException();
		}

		private static bool AllOpen(StringBuilder sb)
		{
			//IL_00f6: Expected I4, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7028]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (sb != null)
			{
				if (sb.Length == 0)
				{
					goto IL_00e2;
				}
				int num = 0;
				while (true)
				{
					int length = sb.Length;
					if (num < length)
					{
						char value = sb[num];
						if ("（([「『【〔〈《“‘" == null)
						{
							break;
						}
						int num2 = "（([「『【〔〈《“‘".IndexOf(value);
						if (num2 >= 0)
						{
							num++;
							continue;
						}
						goto IL_00e2;
					}
					return true;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_00e2:
			return false;
		}

		private static string ThoughtsText(int level, string route, int lang)
		{
			//IL_00e6: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7029]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (level >= 1)
			{
				if (route == null)
				{
					return (string)(object)new NullReferenceException();
				}
				int num = default;
				object obj;
				do
				{
					if (route.Length > 0)
					{
						string text = num.ToString();
						string key = "profile.thoughts." + text + "." + route;
						if (UIText.Has(key))
						{
							string text2 = num.ToString();
							string key2 = "profile.thoughts." + text2 + "." + route;
							return UIText.Get(key2, lang);
						}
					}
					string text3 = num.ToString();
					string key3 = "profile.thoughts." + text3;
					if (!UIText.Has(key3))
					{
						obj = num - 1;
						continue;
					}
					string text4 = num.ToString();
					string key4 = "profile.thoughts." + text4;
					return UIText.Get(key4, lang);
				}
				while ((nint)obj >= 1);
			}
			return "-";
		}

		private unsafe static Transform FindArin(Transform profile)
		{
			//IL_02a3: Expected Obj, but got Ref
			//IL_02bf: Expected Obj, but got Ref
			//IL_00ab: Expected I, but got Obj
			//IL_00c2: Expected Obj, but got Ref
			//IL_00d0: Expected I, but got Obj
			//IL_00f6: Expected I, but got Obj
			//IL_0106: Expected Obj, but got I
			//IL_012c: Expected Obj, but got Ref
			//IL_013a: Expected I, but got Obj
			//IL_0160: Expected Obj, but got I
			//IL_0187: Expected Obj, but got Ref
			//IL_0195: Expected I, but got Obj
			//IL_01cf: Expected Obj, but got Ref
			//IL_01d4: Expected I, but got Obj
			Transform transform2 = default;
			Transform transform = transform2.Find("Arin (1)");
			if (transform == null)
			{
				IEnumerator enumerator = transform2.GetEnumerator();
				IntPtr intPtr = default;
				object obj = default;
				Transform transform3 = default;
				object obj7 = default;
				while (true)
				{
					if (intPtr != (IntPtr)0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
						if (obj != null)
						{
							bool flag = intPtr == (IntPtr)0;
							transform2 = null;
							if (!flag)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
								nint num = (nint)typeof(Transform);
								bool flag2 = (object)transform3 == null;
								object obj2 = (object)(&intPtr);
								nint num2 = (nint)typeof(Transform);
								nint num3 = intPtr;
								Transform transform4 = transform3;
								if (flag2)
								{
									throw new NullReferenceException();
								}
								num3 = (nint)transform3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v84 @ rdx_v15 (Il2CppClass<UnityEngine.Transform>)+130]");
								object obj3 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v184 @ r8_v5 (Il2CppClass<UnityEngine.Transform>)+130]");
								nint num4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v84 @ rdx_v15 (Il2CppClass<UnityEngine.Transform>)+130]");
								bool flag3 = num4 < 0;
								obj2 = (object)(&intPtr);
								num2 = (nint)typeof(Transform);
								transform4 = transform3;
								if (!flag3)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v184 @ r8_v5 (Il2CppClass<UnityEngine.Transform>)+C8]");
									object obj4 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v187 @ rax_v31+FFFFFFF8+v186 @ rax_v30*8]");
									bool flag4 = 0 != (nint)typeof(Transform);
									obj2 = (object)(&intPtr);
									num2 = (nint)typeof(Transform);
									transform4 = transform3;
									if (!flag4)
									{
										GameObject gameObject = transform3.gameObject;
										bool flag5 = (object)gameObject == null;
										obj2 = (object)(&intPtr);
										num2 = unchecked((nint)null);
										transform4 = transform3;
										if (flag5)
										{
											break;
										}
										if (!gameObject.activeSelf)
										{
											continue;
										}
										Transform transform5 = transform3.Find("Eyebrow");
										if (transform5 != null)
										{
											Transform transform6 = transform3.Find("Mouth");
											if (transform6 != null)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDC40");
												return transform3;
											}
										}
										continue;
									}
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							}
							throw new NullReferenceException();
						}
						object obj5 = (object)(&intPtr);
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						object obj6 = (object)(&intPtr);
						obj6 = obj7;
						if (obj7 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
						}
						return null;
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			return transform;
		}

		private static Image Lv5Image(Transform arin)
		{
			//IL_0539: Expected VT, but got Obj
			//IL_005a: Expected VT, but got Obj
			//IL_0077: Expected I, but got Obj
			//IL_0085: Expected VT, but got Obj
			//IL_04e6: Expected I, but got Obj
			//IL_04ee: Expected VT, but got Obj
			//IL_00b8: Expected I, but got Obj
			//IL_00ee: Expected VT, but got Obj
			//IL_013f: Expected VT, but got Obj
			//IL_016d: Expected I, but got Obj
			//IL_017d: Expected Obj, but got I
			//IL_0227: Expected Obj, but got I4
			//IL_0234: Expected I, but got Obj
			//IL_023c: Expected VT, but got Obj
			//IL_026f: Expected Obj, but got I4
			//IL_027c: Expected I, but got Obj
			//IL_0284: Expected VT, but got Obj
			//IL_02c9: Expected Obj, but got I4
			//IL_02dc: Expected I, but got Obj
			//IL_02e4: Expected VT, but got Obj
			//IL_05b5: Expected Obj, but got I4
			//IL_05c8: Expected I, but got Obj
			//IL_03f6: Expected Obj, but got I4
			//IL_0400: Expected I, but got Obj
			//IL_0408: Expected VT, but got Obj
			//IL_060d: Expected Obj, but got I4
			//IL_0620: Expected VT, but got Obj
			Transform transform = default;
			bool flag = (object)transform == null;
			IntPtr intPtr = default;
			nint num = intPtr;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)transform;
			Image component;
			if (!flag)
			{
				Transform transform2 = transform.Find("Lv5");
				if (transform2 == null)
				{
					Type[] array = new Type[2];
					Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					bool flag2 = array == null;
					Type[] array2 = null;
					num = unchecked((nint)null);
					runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
					if (!flag2)
					{
						if ((object)typeFromHandle != null)
						{
							nint num2 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v474 @ rdx_v45 (Il2CppClass<System.Type[]>)+40]");
							num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj = default;
							bool flag3 = obj == null;
							array2 = null;
							runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
							if (flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								Type type = default;
								throw type;
							}
						}
						if (array.Length > 0)
						{
							array[0] = typeFromHandle;
							Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
							if ((object)typeFromHandle2 != null)
							{
								nint num3 = (nint)array;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v529 @ rdx_v43 (Il2CppClass<System.Type[]>)+40]");
								object obj2 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj3 = default;
								bool flag4 = obj3 == null;
								array2 = null;
								Type type2 = typeFromHandle2;
								if (flag4)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj4 = default;
									throw obj4;
								}
							}
							if (array.Length > 1)
							{
								array[1] = typeFromHandle2;
								GameObject gameObject = new GameObject("Lv5", array);
								GameObject gameObject2 = transform.gameObject;
								bool flag5 = (object)gameObject2 == null;
								object obj5 = 0;
								array2 = array;
								num = unchecked((nint)null);
								runtimeTypeHandle = (RuntimeTypeHandle)transform;
								if (!flag5)
								{
									int layer = gameObject2.layer;
									bool flag6 = (object)gameObject == null;
									obj5 = 0;
									array2 = array;
									num = unchecked((nint)null);
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
									if (!flag6)
									{
										gameObject.layer = layer;
										Transform transform3 = gameObject.transform;
										bool flag7 = (object)transform3 == null;
										obj5 = 0;
										array2 = null;
										num = (nint)typeof(RectTransform);
										runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
										if (!flag7)
										{
											bool flag8 = (object)transform3.GetType() != typeof(RectTransform);
											Transform transform4 = null;
											if (!flag8)
											{
												transform4 = transform3;
											}
											bool flag9 = (object)transform4 == null;
											obj5 = 0;
											array2 = null;
											nint num4 = (nint)typeof(RectTransform);
											if (flag9)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
												goto IL_056d;
											}
											transform4.SetParent(transform, worldPositionStays: false);
											Transform transform5 = transform.Find("Body");
											bool flag10 = (object)transform5 == null;
											UnityEngine.Object obj6 = null;
											if (!flag10)
											{
												bool flag11 = (object)transform5.GetType() != typeof(RectTransform);
												obj6 = null;
												if (!flag11)
												{
													obj6 = transform5;
												}
											}
											Vector2 sizeDelta;
											if (!(obj6 != null))
											{
												Vector2 vector = default;
												sizeDelta = vector;
											}
											else
											{
												bool flag12 = (object)obj6 == null;
												obj5 = 0;
												array2 = null;
												num = unchecked((nint)null);
												runtimeTypeHandle = (RuntimeTypeHandle)obj6;
												if (flag12)
												{
													goto IL_050e;
												}
												Vector2 anchorMin = ((RectTransform)obj6).anchorMin;
												((RectTransform)transform4).anchorMin = anchorMin;
												Vector2 anchorMax = ((RectTransform)obj6).anchorMax;
												((RectTransform)transform4).anchorMax = anchorMax;
												Vector2 pivot = ((RectTransform)obj6).pivot;
												((RectTransform)transform4).pivot = pivot;
												Vector2 anchoredPosition = ((RectTransform)obj6).anchoredPosition;
												((RectTransform)transform4).anchoredPosition = anchoredPosition;
												Vector2 sizeDelta2 = ((RectTransform)obj6).sizeDelta;
												sizeDelta = sizeDelta2;
											}
											((RectTransform)transform4).sizeDelta = sizeDelta;
											component = gameObject.GetComponent<Image>();
											bool flag13 = (object)component == null;
											obj5 = 0;
											array2 = null;
											num = 0;
											runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
											if (!flag13)
											{
												component.raycastTarget = false;
												gameObject.SetActive(value: false);
												goto IL_062e;
											}
										}
									}
								}
								goto IL_050e;
							}
						}
						goto IL_056d;
					}
				}
				else
				{
					bool flag14 = (object)transform2 == null;
					Type[] array2 = null;
					num = unchecked((nint)null);
					runtimeTypeHandle = (RuntimeTypeHandle)transform2;
					if (!flag14)
					{
						component = transform2.GetComponent<Image>();
						goto IL_062e;
					}
				}
			}
			goto IL_050e;
			IL_056d:
			return (Image)(object)new IndexOutOfRangeException();
			IL_062e:
			return component;
			IL_050e:
			throw new NullReferenceException();
		}

		private static void SetActive(Transform arin, string name, bool on)
		{
			Transform transform = arin.Find(name);
			if (transform != null)
			{
				GameObject gameObject = transform.gameObject;
				bool activeSelf = gameObject.activeSelf;
				if (activeSelf != on)
				{
					GameObject gameObject2 = transform.gameObject;
					gameObject2.SetActive(on);
				}
			}
		}

		private static void SetSprite(Transform arin, string name, Sprite sprite)
		{
			if (sprite != null)
			{
				Transform transform = arin.Find(name);
				Image image;
				if (transform != null)
				{
					Image component = transform.GetComponent<Image>();
					image = component;
				}
				else
				{
					image = null;
				}
				if (image != null)
				{
					image.sprite = sprite;
				}
			}
		}

		static ProfileArinLook()
		{
			int[] array = new int[3] { 1, 1, 16 };
			int[] array2 = new int[3] { 1, 4, 11 };
			int[] array3 = new int[3] { 4, 1, 17 };
			int[] array4 = new int[3] { 3, 1, 13 };
			Faces = new int[4][] { array, array2, array3, array4 };
			UsualLayers = new string[6] { "Body", "Clothes", "Hair", "Eyebrow", "Eye", "Mouth" };
			OffLayers = new string[3] { "Eye_off", "Blushing", "Contempt" };
			ValueNames = new string[8] { "Name_", "Age_", "Birthday_", "Height_", "Weight_", "Size_", "BWH_", "Interest_" };
			LangObjects = new string[5] { "Text_JP", "Text_EN", "Text_KR", "Text_TW", "Text_CN" };
			Dictionary<Text, int> baseFont = new Dictionary<Text, int>();
			BaseFont = baseFont;
		}
	}
}
