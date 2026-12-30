using System;
using System.Collections;
using System.Collections.Generic;
using Cpp2ILInjected;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public class PlayerController : MonoBehaviour
	{
		private Dictionary<string, PoseGroup> poses;

		private Vector3 stand_b4_originalBodyPos;

		private Vector3 stand_b4_originalArmPos;

		private bool stand_b4_originalsCached;

		private float stand_b4_currentOffsetPixels;

		private PingPongLoop bodyAlternation;

		private readonly Dictionary<string, Vector3> standOverlayOriginalPos;

		public string CurrentPoseName { get; private set; }

		public int CurrentBodyIndex { get; private set; }

		public string CurrentArmName { get; private set; }

		private void Awake()
		{
			ParseAllPoses();
		}

		private void ParseAllPoses()
		{
			poses.Clear();
			Transform transform = base.transform;
			int num = 0;
			int num2 = 0;
			while (true)
			{
				int childCount = transform.childCount;
				if (num >= childCount)
				{
					break;
				}
				Transform transform2 = base.transform;
				Transform child = transform2.GetChild(num2);
				GameObject gameObject = child.gameObject;
				PoseGroup value = PoseGroupParser.Parse(gameObject);
				string key = gameObject.name;
				((Dictionary<object, object>)(object)poses)[(object)key] = value;
				num2++;
				transform = base.transform;
				num = num2;
			}
			int count = poses.Count;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Dictionary<string, PoseGroup>.KeyCollection keys = poses.Keys;
			string arg = string.Join(", ", keys);
			object arg2 = default;
			string message = $"[PlayerController] Parsed {arg2} poses: {arg}";
			Debug.Log(message);
		}

		public void SetPose(string poseName)
		{
			//IL_00c7: Expected I4, but got I8
			RestoreStandB4Original();
			if (bodyAlternation != null)
			{
				bodyAlternation.Stop();
			}
			if (poses.ContainsKey(poseName))
			{
				Transform parent = transform;
				GameObjectUtils.ActivateOnlyChild(parent, poseName);
				CurrentPoseName = poseName;
				object obj = ((Dictionary<object, object>)(object)poses)[(object)poseName];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v78 @ rax_v14 (System.Object)+20]");
				if ((nint)0 == 0)
				{
					SetBodyIndex(0);
					return;
				}
				CurrentBodyIndex = -1;
				CurrentArmName = null;
			}
			else
			{
				string message = "[PlayerController] Pose '" + poseName + "' not found";
				Debug.LogWarning(message);
			}
		}

		public unsafe void SetBodyIndex(int index)
		{
			//IL_00a4: Expected VT, but got Ref
			//IL_00ed: Expected Obj, but got I
			RestoreStandB4Original();
			PoseGroup currentPose = GetCurrentPose();
			if (currentPose == null || currentPose.isSingleImage)
			{
				return;
			}
			if (index >= 0)
			{
				List<BodyArmGroup> bodyGroups = currentPose.bodyGroups;
				if (index < bodyGroups._size)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					List<object>.Enumerator enumerator = default;
					object obj = default;
					List<object>.Enumerator enumerator3 = default;
					GameObject gameObject = default;
					while (true)
					{
						if (enumerator.MoveNext())
						{
							bool flag = obj == null;
							List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
							if (flag)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v447 @ stack_-90+10]");
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v447 @ stack_-90+10]");
								((GameObject)0).SetActive(value: false);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v447 @ stack_-90+18]");
								if ((nint)0 != 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
									while (enumerator3.MoveNext())
									{
										if ((object)gameObject != null)
										{
											gameObject.SetActive(value: false);
											continue;
										}
										throw new NullReferenceException();
									}
									((List<GameObject>.Enumerator*)(&enumerator3))->Dispose();
									continue;
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						((List<BodyArmGroup>.Enumerator*)(&enumerator))->Dispose();
						BodyArmGroup bodyArmGroup = currentPose.bodyGroups[index];
						bodyArmGroup.body.SetActive(value: true);
						CurrentBodyIndex = index;
						List<GameObject> arms = bodyArmGroup.arms;
						if (arms._size <= 0)
						{
							CurrentArmName = null;
							return;
						}
						GameObject gameObject2 = arms[0];
						gameObject2.SetActive(value: true);
						GameObject gameObject3 = bodyArmGroup.arms[0];
						string text = gameObject3.name;
						CurrentArmName = text;
						return;
					}
					throw new NullReferenceException();
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg = default;
			object arg2 = default;
			string message = $"[PlayerController] Body index {arg} out of range ({arg2} groups)";
			Debug.LogWarning(message);
		}

		public unsafe void SetArm(string armName)
		{
			//IL_00ac: Expected Obj, but got I4
			//IL_00c9: Expected VT, but got Ref
			//IL_012a: Expected Obj, but got I4
			RestoreStandB4Original();
			PoseGroup currentPose = GetCurrentPose();
			if (currentPose == null || currentPose.isSingleImage || CurrentBodyIndex < 0)
			{
				return;
			}
			List<BodyArmGroup> bodyGroups = currentPose.bodyGroups;
			if (CurrentBodyIndex >= bodyGroups._size)
			{
				return;
			}
			BodyArmGroup bodyArmGroup = bodyGroups[CurrentBodyIndex];
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			object obj = 0;
			List<object>.Enumerator enumerator = default;
			UnityEngine.Object obj2 = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					bool flag = (object)obj2 == null;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (flag)
					{
						break;
					}
					string actual = obj2.name;
					bool flag2 = SingleSlot.NameMatches(actual, armName);
					((GameObject)obj2).SetActive(flag2);
					if (flag2)
					{
						obj = 1;
					}
					continue;
				}
				((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
				if (obj == null)
				{
					string message = "[PlayerController] No Arm '" + armName + "' in the current Body group";
					Debug.LogWarning(message);
				}
				else
				{
					CurrentArmName = armName;
				}
				return;
			}
			throw new NullReferenceException();
		}

		public PoseGroup GetCurrentPose()
		{
			if (!string.IsNullOrEmpty(CurrentPoseName))
			{
				if (poses == null)
				{
					return (PoseGroup)(object)new NullReferenceException();
				}
				if (((Dictionary<object, object>)(object)poses).TryGetValue((object)CurrentPoseName, out object value))
				{
					return (PoseGroup)value;
				}
			}
			return null;
		}

		public List<string> GetPoseNames()
		{
			if (poses != null)
			{
				Dictionary<string, PoseGroup>.KeyCollection keys = poses.Keys;
				return (List<string>)(object)new List<object>(keys);
			}
			return (List<string>)(object)new NullReferenceException();
		}

		public int GetBodyCount(string poseName)
		{
			//IL_00a8: Expected I4, but got Obj
			//IL_0062: Expected Obj, but got I
			if (poses != null)
			{
				if (!((Dictionary<object, object>)(object)poses).TryGetValue((object)poseName, out object value))
				{
					return 0;
				}
				if (value != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v46 @ stack_8_v3 (System.Object)+18]");
					object obj = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v46 @ stack_8_v3 (System.Object)+18]");
					if ((nint)0 != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rax_v7+18]");
						return 0;
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		public unsafe List<string> GetArmNames(string poseName, int bodyIndex)
		{
			List<string> list = new List<string>();
			Dictionary<object, object> dictionary = (Dictionary<object, object>)(object)poses;
			if (poses != null)
			{
				if (!((Dictionary<object, object>)(object)poses).TryGetValue((object)poseName, out object value) || bodyIndex < 0)
				{
					goto IL_0309;
				}
				bool flag = value == null;
				dictionary = (Dictionary<object, object>)value;
				if (!flag)
				{
					List<BodyArmGroup> entries = (List<BodyArmGroup>)(object)((Dictionary<object, object>)value)._entries;
					bool flag2 = ((Dictionary<object, object>)value)._entries == null;
					dictionary = (Dictionary<object, object>)value;
					if (!flag2)
					{
						if (bodyIndex >= entries._size)
						{
							goto IL_0309;
						}
						BodyArmGroup bodyArmGroup = ((List<BodyArmGroup>)(object)((Dictionary<object, object>)value)._entries)[bodyIndex];
						bool flag3 = bodyArmGroup == null;
						dictionary = (Dictionary<object, object>)(object)((Dictionary<object, object>)value)._entries;
						if (!flag3)
						{
							bool flag4 = bodyArmGroup.arms == null;
							dictionary = (Dictionary<object, object>)(object)((Dictionary<object, object>)value)._entries;
							if (!flag4)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
								nint num = 0;
								List<object>.Enumerator enumerator = default;
								UnityEngine.Object obj = default;
								while (enumerator.MoveNext())
								{
									bool flag5 = (object)obj == null;
									dictionary = (Dictionary<object, object>)(object)obj;
									if (!flag5)
									{
										string item = obj.name;
										bool flag6 = list == null;
										dictionary = (Dictionary<object, object>)(object)obj;
										if (!flag6)
										{
											int version = list._version + 1;
											list._version = version;
											dictionary = (Dictionary<object, object>)(object)list._items;
											num = list._size;
											if (list._items != null)
											{
												if (list._size >= (nint)dictionary._entries)
												{
													((List<object>)(object)list).AddWithResize((object)item);
													num = 0;
													continue;
												}
												int size = list._size + 1;
												list._size = size;
												if (list._size < (nint)dictionary._entries)
												{
													continue;
												}
												throw new IndexOutOfRangeException();
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
								goto IL_0309;
							}
						}
					}
				}
			}
			throw new NullReferenceException();
			IL_0309:
			return list;
		}

		public unsafe void StartBodyAlternation(float interval = 0.5f)
		{
			//IL_00df: Expected VT, but got Ref
			//IL_010c: Expected VT, but got Ref
			object message;
			if (CurrentPoseName == "Player_sex")
			{
				PoseGroup currentPose = GetCurrentPose();
				if (currentPose == null || currentPose.isSingleImage)
				{
					return;
				}
				List<BodyArmGroup> bodyGroups = currentPose.bodyGroups;
				if (bodyGroups._size >= 2)
				{
					BodyArmGroup bodyArmGroup = bodyGroups[0];
					BodyArmGroup bodyArmGroup2 = currentPose.bodyGroups[1];
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					List<object>.Enumerator enumerator = default;
					object obj = default;
					List<object>.Enumerator enumerator3 = default;
					GameObject gameObject = default;
					while (true)
					{
						if (enumerator.MoveNext())
						{
							bool flag = obj == null;
							List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
							if (flag)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v397 @ stack_-88+18]");
							bool flag2 = (nint)0 == 0;
							enumerator2 = (List<object>.Enumerator)(&enumerator);
							if (!flag2)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
								while (enumerator3.MoveNext())
								{
									if ((object)gameObject != null)
									{
										gameObject.SetActive(value: true);
										continue;
									}
									throw new NullReferenceException();
								}
								((List<GameObject>.Enumerator*)(&enumerator3))->Dispose();
								continue;
							}
							throw new NullReferenceException();
						}
						((List<BodyArmGroup>.Enumerator*)(&enumerator))->Dispose();
						if (bodyAlternation == null)
						{
							PingPongLoop pingPongLoop = new PingPongLoop(this);
							bodyAlternation = pingPongLoop;
						}
						bodyAlternation.Start(bodyArmGroup.body, bodyArmGroup2.body, interval);
						return;
					}
					throw new NullReferenceException();
				}
				message = "[PlayerController] Player_sex has fewer than 2 Body groups, cannot toggle";
			}
			else
			{
				string text = "[PlayerController] StartBodyAlternation is for Player_sex only (current: " + CurrentPoseName + ")";
				message = text;
			}
			Debug.LogWarning(message);
		}

		public void StopBodyAlternation()
		{
			if (bodyAlternation != null)
			{
				bodyAlternation.Stop();
			}
			PoseGroup currentPose = GetCurrentPose();
			if (currentPose != null && !currentPose.isSingleImage)
			{
				List<BodyArmGroup> bodyGroups = currentPose.bodyGroups;
				if (bodyGroups._size >= 2)
				{
					BodyArmGroup bodyArmGroup = bodyGroups[0];
					bodyArmGroup.body.SetActive(value: true);
					BodyArmGroup bodyArmGroup2 = currentPose.bodyGroups[1];
					bodyArmGroup2.body.SetActive(value: false);
				}
			}
		}

		public unsafe void SetSexBody(int index)
		{
			//IL_0102: Expected Obj, but got I4
			//IL_0174: Expected VT, but got Ref
			//IL_01a1: Expected VT, but got Ref
			if (CurrentPoseName == "Player_sex")
			{
				PoseGroup currentPose = GetCurrentPose();
				if (currentPose == null || currentPose.isSingleImage || index < 0)
				{
					return;
				}
				List<BodyArmGroup> bodyGroups = currentPose.bodyGroups;
				if (index >= bodyGroups._size)
				{
					return;
				}
				int num = 0;
				int num2 = 0;
				while (true)
				{
					List<BodyArmGroup> bodyGroups2 = currentPose.bodyGroups;
					if (num2 >= bodyGroups2._size)
					{
						break;
					}
					BodyArmGroup bodyArmGroup = bodyGroups2[num];
					object obj = num - index;
					bool active = obj == null;
					bodyArmGroup.body.SetActive(active);
					num++;
					num2 = num;
				}
				CurrentBodyIndex = index;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				object obj2 = default;
				List<object>.Enumerator enumerator3 = default;
				GameObject gameObject = default;
				while (true)
				{
					if (enumerator.MoveNext())
					{
						bool flag = obj2 == null;
						List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
						if (flag)
						{
							break;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v418 @ stack_-68+18]");
						bool flag2 = (nint)0 == 0;
						enumerator2 = (List<object>.Enumerator)(&enumerator);
						if (!flag2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
							while (enumerator3.MoveNext())
							{
								if ((object)gameObject != null)
								{
									gameObject.SetActive(value: true);
									continue;
								}
								throw new NullReferenceException();
							}
							((List<GameObject>.Enumerator*)(&enumerator3))->Dispose();
							continue;
						}
						throw new NullReferenceException();
					}
					((List<BodyArmGroup>.Enumerator*)(&enumerator))->Dispose();
					return;
				}
				throw new NullReferenceException();
			}
			string message = "[PlayerController] SetSexBody is for Player_sex only (current: " + CurrentPoseName + ")";
			Debug.LogWarning(message);
		}

		public unsafe void SetStandB4OffsetPixels(float pixels)
		{
			//IL_00f1: Expected VT, but got Ref
			//IL_011d: Expected VT, but got Ref
			//IL_01cc: Expected VT, but got Ref
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B8A]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (CurrentPoseName == "Player_stand" && CurrentBodyIndex == 4 && !string.IsNullOrEmpty(CurrentArmName) && SingleSlot.NameMatches(CurrentArmName, "Arm1"))
			{
				CacheStandB4Originals();
				PoseGroup currentPose = GetCurrentPose();
				BodyArmGroup bodyArmGroup = currentPose.bodyGroups[4];
				Transform transform = bodyArmGroup.body.transform;
				object obj = default;
				transform.localPosition = (Vector3)(&obj);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				UnityEngine.Object obj2 = default;
				while (true)
				{
					if (enumerator.MoveNext())
					{
						bool flag = (object)obj2 == null;
						List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
						if (!flag)
						{
							string actual = obj2.name;
							if (SingleSlot.NameMatches(actual, "Arm1"))
							{
								if ((object)obj2 == null)
								{
									throw new NullReferenceException();
								}
								if (((GameObject)obj2).activeSelf)
								{
									Transform transform2 = ((GameObject)obj2).transform;
									transform2.localPosition = (Vector3)(&obj);
									((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
									break;
								}
							}
							continue;
						}
						throw new NullReferenceException();
					}
					((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
					break;
				}
				stand_b4_currentOffsetPixels = pixels;
			}
			else
			{
				Debug.LogWarning("[PlayerController] SetStandB4OffsetPixels only works with Player_stand + Body[4] + Arm1");
			}
		}

		private unsafe void CacheStandB4Originals()
		{
			//IL_00b3: Expected Obj, but got I
			//IL_0114: Expected Obj, but got I
			//IL_01a6: Expected VT, but got F4
			//IL_01f9: Expected Obj, but got Ref
			//IL_02a8: Expected VT, but got F4
			if (stand_b4_originalsCached)
			{
				return;
			}
			if (poses != null)
			{
				if (!poses.ContainsKey("Player_stand"))
				{
					return;
				}
				if (poses != null)
				{
					object obj = ((Dictionary<object, object>)(object)poses)[(object)"Player_stand"];
					if (obj == null)
					{
						return;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ rax_v13 (System.Object)+18]");
					List<BodyArmGroup> list = (List<BodyArmGroup>)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ rax_v13 (System.Object)+18]");
					if ((nint)0 != 0)
					{
						if (list._size <= 4)
						{
							return;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ rax_v13 (System.Object)+18]");
						BodyArmGroup bodyArmGroup = ((List<BodyArmGroup>)0)[4];
						if (bodyArmGroup != null && (object)bodyArmGroup.body != null)
						{
							Transform transform = bodyArmGroup.body.transform;
							if ((object)transform != null)
							{
								Vector3 localPosition = transform.localPosition;
								stand_b4_originalBodyPos = (Vector3)localPosition.x;
								_ = localPosition.z;
								if (bodyArmGroup.arms != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
									List<object>.Enumerator enumerator = default;
									UnityEngine.Object obj2 = default;
									while (true)
									{
										if (enumerator.MoveNext())
										{
											bool flag = (object)obj2 == null;
											string text = (string)(&enumerator);
											if (!flag)
											{
												string actual = obj2.name;
												if (SingleSlot.NameMatches(actual, "Arm1"))
												{
													if ((object)obj2 != null)
													{
														Transform transform2 = ((GameObject)obj2).transform;
														if ((object)transform2 != null)
														{
															Vector3 localPosition2 = transform2.localPosition;
															stand_b4_originalArmPos = (Vector3)localPosition2.x;
															_ = localPosition2.z;
															((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
															break;
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												continue;
											}
											throw new NullReferenceException();
										}
										((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
										break;
									}
									stand_b4_originalsCached = true;
									return;
								}
							}
						}
					}
				}
			}
			throw new NullReferenceException();
		}

		private bool IsStandB4Arm1Combo()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B8A]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (CurrentPoseName == "Player_stand" && CurrentBodyIndex == 4 && !string.IsNullOrEmpty(CurrentArmName))
			{
				return SingleSlot.NameMatches(CurrentArmName, "Arm1");
			}
			return false;
		}

		private unsafe void RestoreStandB4Original()
		{
			//IL_00dd: Expected Obj, but got I
			//IL_013e: Expected Obj, but got I
			//IL_01c1: Expected VT, but got Ref
			//IL_020a: Expected Obj, but got Ref
			//IL_02ab: Expected VT, but got Ref
			if (!stand_b4_originalsCached)
			{
				return;
			}
			bool flag = stand_b4_currentOffsetPixels == 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001804839DCh\"");
			if (flag)
			{
				return;
			}
			if (poses != null)
			{
				if (!poses.ContainsKey("Player_stand"))
				{
					return;
				}
				if (poses != null)
				{
					object obj = ((Dictionary<object, object>)(object)poses)[(object)"Player_stand"];
					if (obj == null)
					{
						return;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v95 @ rax_v13 (System.Object)+18]");
					List<BodyArmGroup> list = (List<BodyArmGroup>)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v95 @ rax_v13 (System.Object)+18]");
					if ((nint)0 != 0)
					{
						if (list._size <= 4)
						{
							return;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v95 @ rax_v13 (System.Object)+18]");
						BodyArmGroup bodyArmGroup = ((List<BodyArmGroup>)0)[4];
						if (bodyArmGroup != null && (object)bodyArmGroup.body != null)
						{
							Transform transform = bodyArmGroup.body.transform;
							if ((object)transform != null)
							{
								Vector3 vector = default;
								transform.localPosition = (Vector3)(&vector);
								if (bodyArmGroup.arms != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
									List<object>.Enumerator enumerator = default;
									UnityEngine.Object obj2 = default;
									while (true)
									{
										if (enumerator.MoveNext())
										{
											bool flag2 = (object)obj2 == null;
											string text = (string)(&enumerator);
											if (!flag2)
											{
												string actual = obj2.name;
												if (SingleSlot.NameMatches(actual, "Arm1"))
												{
													if ((object)obj2 != null)
													{
														Transform transform2 = ((GameObject)obj2).transform;
														if ((object)transform2 != null)
														{
															transform2.localPosition = (Vector3)(&vector);
															((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
															break;
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												continue;
											}
											throw new NullReferenceException();
										}
										((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
										break;
									}
									stand_b4_currentOffsetPixels = 0f;
									return;
								}
							}
						}
					}
				}
			}
			throw new NullReferenceException();
		}

		public unsafe bool ToggleStandArmOverlay(string overlayName, bool on)
		{
			//IL_0992: Expected I, but got Obj
			//IL_00b2: Expected Obj, but got I
			//IL_0121: Expected Obj, but got I
			//IL_013d: Expected Obj, but got I4
			//IL_01ba: Expected Obj, but got Ref
			//IL_01fc: Expected I, but got Obj
			//IL_05a7: Expected VT, but got Ref
			//IL_05f1: Expected I, but got Obj
			//IL_0977: Expected Obj, but got Ref
			//IL_0668: Expected VT, but got Ref
			//IL_061f: Expected I, but got Obj
			//IL_055f: Expected VT, but got Ref
			//IL_02dc: Expected I, but got Obj
			//IL_0303: Expected VT, but got Ref
			//IL_0311: Expected I, but got Obj
			//IL_032f: Expected I, but got Obj
			//IL_033f: Expected Obj, but got I
			//IL_0375: Expected VT, but got Ref
			//IL_0383: Expected I, but got Obj
			//IL_03a1: Expected Obj, but got I
			//IL_03d8: Expected VT, but got Ref
			//IL_03e6: Expected I, but got Obj
			//IL_08e2: Expected VT, but got Ref
			//IL_0765: Expected VT, but got Ref
			//IL_0474: Expected VT, but got Ref
			//IL_0479: Expected I, but got Obj
			//IL_047e: Expected I, but got Obj
			//IL_0856: Expected VT, but got Ref
			//IL_04d3: Expected I, but got Obj
			//IL_0508: Expected VT, but got Ref
			//IL_050d: Expected I, but got Obj
			//IL_0512: Expected I, but got Obj
			//IL_0543: Expected Obj, but got I4
			//IL_0548: Expected I, but got Obj
			bool flag = poses == null;
			string text = overlayName;
			nint num = (on ? 1 : 0);
			List<object>.Enumerator enumerator3 = default;
			UnityEngine.Object obj2 = default;
			IntPtr intPtr = default;
			UnityEngine.Object obj5 = default;
			UnityEngine.Object obj10;
			UnityEngine.Object obj6;
			UnityEngine.Object obj7;
			List<object>.Enumerator enumerator;
			nint num3;
			if (!flag)
			{
				if (!poses.ContainsKey("Player_stand"))
				{
					goto IL_097c;
				}
				bool flag2 = poses == null;
				text = "Player_stand";
				num = 0;
				if (!flag2)
				{
					object obj = ((Dictionary<object, object>)(object)poses)[(object)"Player_stand"];
					if (obj == null)
					{
						goto IL_097c;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rax_v60 (System.Object)+18]");
					List<BodyArmGroup> list = (List<BodyArmGroup>)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rax_v60 (System.Object)+18]");
					bool flag3 = (nint)0 == 0;
					text = "Player_stand";
					num = 0;
					if (!flag3)
					{
						if (list._size <= 4)
						{
							goto IL_097c;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rax_v60 (System.Object)+18]");
						BodyArmGroup bodyArmGroup = ((List<BodyArmGroup>)0)[4];
						bool flag4 = bodyArmGroup == null;
						text = (string)4;
						num = 0;
						if (!flag4)
						{
							text = (string)(object)bodyArmGroup.arms;
							bool flag5 = bodyArmGroup.arms == null;
							num = 0;
							if (!flag5)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
								List<object>.Enumerator enumerator2 = default;
								enumerator = enumerator2;
								num = 0;
								object obj3 = default;
								while (enumerator3.MoveNext())
								{
									bool flag6 = (object)obj2 == null;
									GameObject gameObject = (GameObject)(&enumerator3);
									if (!flag6)
									{
										string text2 = obj2.name;
										bool flag7 = SingleSlot.NameMatches(text2, "Arm1");
										bool flag8 = !flag7;
										num = unchecked((nint)null);
										if (flag8)
										{
											continue;
										}
										bool flag9 = (object)obj2 == null;
										gameObject = (GameObject)(object)text2;
										if (!flag9)
										{
											Transform transform = ((GameObject)obj2).transform;
											bool flag10 = (object)transform == null;
											gameObject = (GameObject)obj2;
											if (!flag10)
											{
												IEnumerator enumerator4 = transform.GetEnumerator();
												Transform transform2 = transform;
												while (true)
												{
													bool flag11 = intPtr == (IntPtr)0;
													gameObject = (GameObject)(object)transform2;
													if (!flag11)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
														if (obj3 == null)
														{
															break;
														}
														bool flag12 = intPtr == (IntPtr)0;
														UnityEngine.Object obj4 = null;
														if (!flag12)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
															nint num2 = (nint)typeof(Transform);
															bool flag13 = (object)obj5 == null;
															obj6 = obj5;
															obj7 = obj2;
															enumerator = (List<object>.Enumerator)(&intPtr);
															num3 = (nint)typeof(Transform);
															num = intPtr;
															if (flag13)
															{
																throw new NullReferenceException();
															}
															num = (nint)obj5;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v254 @ rdx_v74 (Il2CppClass<UnityEngine.Transform>)+130]");
															object obj8 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v672 @ r8_v22 (Il2CppMethodInfo)+130]");
															nint num4 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v254 @ rdx_v74 (Il2CppClass<UnityEngine.Transform>)+130]");
															bool flag14 = num4 < 0;
															obj6 = obj5;
															obj7 = obj2;
															enumerator = (List<object>.Enumerator)(&intPtr);
															num3 = (nint)typeof(Transform);
															if (!flag14)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v672 @ r8_v22 (Il2CppMethodInfo)+C8]");
																object obj9 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v710 @ rax_v116+FFFFFFF8+v709 @ rax_v115*8]");
																bool flag15 = 0 != (nint)typeof(Transform);
																obj6 = obj5;
																obj7 = obj2;
																enumerator = (List<object>.Enumerator)(&intPtr);
																num3 = (nint)typeof(Transform);
																if (!flag15)
																{
																	string text3 = obj5.name;
																	bool flag16 = SingleSlot.NameMatches(text3, overlayName);
																	bool flag17 = !flag16;
																	obj6 = obj5;
																	transform2 = (Transform)(object)text3;
																	if (flag17)
																	{
																		continue;
																	}
																	goto IL_0440;
																}
															}
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
															obj4 = obj6;
														}
														gameObject = (GameObject)obj4;
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18047AE10");
												enumerator = (List<object>.Enumerator)(&intPtr);
												num = intPtr;
												continue;
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
								text = (string)(object)bodyArmGroup.arms;
								bool flag18 = bodyArmGroup.arms == null;
								obj7 = obj2;
								if (!flag18)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
									nint num5 = 0;
									while (true)
									{
										if (enumerator3.MoveNext())
										{
											bool flag19 = (object)obj2 == null;
											List<object>.Enumerator enumerator5 = (List<object>.Enumerator)(&enumerator3);
											if (!flag19)
											{
												string actual = obj2.name;
												bool flag20 = SingleSlot.NameMatches(actual, "Arm1");
												bool flag21 = !flag20;
												obj6 = obj2;
												num5 = unchecked((nint)null);
												if (!flag21)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
													obj6 = obj2;
													obj10 = obj2;
													num = unchecked((nint)null);
													break;
												}
												continue;
											}
											throw new NullReferenceException();
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
										obj10 = null;
										num = num5;
										break;
									}
									text = (string)(object)bodyArmGroup.arms;
									bool flag22 = bodyArmGroup.arms == null;
									obj7 = obj2;
									enumerator = enumerator2;
									if (!flag22)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
										while (enumerator3.MoveNext())
										{
											bool flag23 = (object)obj2 == null;
											List<object>.Enumerator enumerator6 = (List<object>.Enumerator)(&enumerator3);
											if (!flag23)
											{
												string actual2 = obj2.name;
												if (!SingleSlot.NameMatches(actual2, overlayName))
												{
													continue;
												}
												goto IL_06b3;
											}
											throw new NullReferenceException();
										}
										((ValueType)(&enumerator3))._002Ector();
										goto IL_097c;
									}
								}
							}
						}
					}
				}
			}
			num3 = (nint)text;
			throw new NullReferenceException();
			IL_097c:
			return false;
			IL_0960:
			return true;
			IL_0440:
			GameObject gameObject2 = ((Component)obj5).gameObject;
			bool flag24 = (object)gameObject2 == null;
			obj6 = obj5;
			obj7 = obj2;
			enumerator = (List<object>.Enumerator)(&intPtr);
			num3 = unchecked((nint)null);
			num = unchecked((nint)null);
			bool flag25 = default;
			if (!flag24)
			{
				gameObject2.SetActive(flag25);
				SpriteRenderer component = ((GameObject)obj2).GetComponent<SpriteRenderer>();
				bool flag26 = component != null;
				bool flag27 = !flag26;
				UnityEngine.Object obj11 = null;
				nint num6 = unchecked((nint)null);
				if (!flag27)
				{
					bool flag28 = (object)component == null;
					obj6 = component;
					obj7 = obj2;
					enumerator = (List<object>.Enumerator)(&intPtr);
					num3 = unchecked((nint)null);
					num = unchecked((nint)null);
					if (flag28)
					{
						throw new NullReferenceException();
					}
					bool flag29 = (component.enabled = (byte)((on ? 1u : 0u) ^ 1u) != 0);
					obj11 = (UnityEngine.Object)flag29;
					num6 = unchecked((nint)null);
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18047AE10");
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
				goto IL_0960;
			}
			throw new NullReferenceException();
			IL_06b3:
			Vector3 vector = default;
			if (!flag25)
			{
				if (standOverlayOriginalPos == null)
				{
					throw new NullReferenceException();
				}
				if (((Dictionary<object, Vector3>)(object)standOverlayOriginalPos).TryGetValue((object)overlayName, out Vector3 _))
				{
					if ((object)obj2 == null)
					{
						throw new NullReferenceException();
					}
					Transform transform3 = ((GameObject)obj2).transform;
					if ((object)transform3 == null)
					{
						throw new NullReferenceException();
					}
					transform3.localPosition = (Vector3)(&vector);
				}
				else if ((object)obj2 == null)
				{
					throw new NullReferenceException();
				}
			}
			else
			{
				if (standOverlayOriginalPos == null)
				{
					throw new NullReferenceException();
				}
				if (!standOverlayOriginalPos.ContainsKey(overlayName))
				{
					if ((object)obj2 == null)
					{
						throw new NullReferenceException();
					}
					Transform transform4 = ((GameObject)obj2).transform;
					if ((object)transform4 == null)
					{
						throw new NullReferenceException();
					}
					Vector3 localPosition = transform4.localPosition;
					if (standOverlayOriginalPos == null)
					{
						throw new NullReferenceException();
					}
					float num7 = default;
					((Dictionary<object, Vector3>)(object)standOverlayOriginalPos)[(object)overlayName] = (Vector3)(&num7);
				}
				else if ((object)obj2 == null)
				{
					throw new NullReferenceException();
				}
				Transform transform5 = ((GameObject)obj2).transform;
				if (standOverlayOriginalPos == null)
				{
					throw new NullReferenceException();
				}
				Vector3 vector2 = ((Dictionary<object, Vector3>)(object)standOverlayOriginalPos)[(object)overlayName];
				if ((object)transform5 == null)
				{
					throw new NullReferenceException();
				}
				transform5.localPosition = (Vector3)(&vector);
			}
			((GameObject)obj2).SetActive(flag25);
			if (obj10 != null)
			{
				if ((object)obj10 == null)
				{
					throw new NullReferenceException();
				}
				bool active = (byte)((on ? 1u : 0u) ^ 1u) != 0;
				((GameObject)obj10).SetActive(active);
			}
			((List<GameObject>.Enumerator*)(&enumerator3))->Dispose();
			goto IL_0960;
		}

		public PlayerController()
		{
			Dictionary<string, PoseGroup> dictionary = new Dictionary<string, PoseGroup>();
			poses = dictionary;
			standOverlayOriginalPos = new Dictionary<string, Vector3>();
		}
	}
}
