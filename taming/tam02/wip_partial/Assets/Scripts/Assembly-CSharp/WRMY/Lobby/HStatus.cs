using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace WRMY.Lobby
{
	public static class HStatus
	{
		private class Contact
		{
			public int[] parts;

			public bool lips;

			public bool tongue;

			public string by;
		}

		private class LifeEvent
		{
			public string id;

			public int[] parts;

			public float perYear;

			public int min;

			public int max;
		}

		[CompilerGenerated]
		private sealed class _003CReadCsv_003Ed__38 : IEnumerable<string[]>, IEnumerable, IEnumerator<string[]>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private string[] _003C_003E2__current;

			private int _003C_003El__initialThreadId;

			private string resource;

			public string _003C_003E3__resource;

			private bool _003Cheader_003E5__2;

			private string[] _003C_003E7__wrap2;

			private int _003C_003E7__wrap3;

			string[] IEnumerator<string[]>.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			object IEnumerator.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			[DebuggerHidden]
			public _003CReadCsv_003Ed__38(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
				int currentManagedThreadId = Environment.CurrentManagedThreadId;
				_003C_003El__initialThreadId = currentManagedThreadId;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_0101: Expected I4, but got I8
				//IL_0365: Expected I4, but got Obj
				//IL_020f: Expected Obj, but got I4
				//IL_0286: Unknown result type (might be due to invalid IL or missing references)
				//IL_028b: Expected Obj, but got Unknown
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					TextAsset textAsset = Resources.Load<TextAsset>(resource);
					if (textAsset != null)
					{
						_003Cheader_003E5__2 = true;
						string text = textAsset.text;
						string[] array = text.Split('\n');
						_003C_003E7__wrap2 = array;
						_003C_003E7__wrap3 = 0;
						goto IL_0348;
					}
					string message = "[HStatus] Missing Resources/" + resource + ".csv";
					Debug.LogWarning(message);
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					goto IL_0365;
				}
				return false;
				IL_0365:
				int num = _003C_003E7__wrap3 + 1;
				_003C_003E7__wrap3 = num;
				goto IL_0348;
				IL_0357:
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
				IL_0348:
				string[] array2 = _003C_003E7__wrap2;
				if (_003C_003E7__wrap3 < array2.Length)
				{
					string[] array3 = _003C_003E7__wrap2;
					int num2 = _003C_003E7__wrap3;
					if (_003C_003E7__wrap3 >= array3.Length)
					{
						goto IL_0357;
					}
					string text2 = array3[num2].Trim();
					if (text2.Length != 0)
					{
						char c = text2[0];
						if (c != '#')
						{
							if (!_003Cheader_003E5__2)
							{
								string[] array4 = text2.Split(',');
								object obj = 0;
								while ((nint)obj < array4.Length)
								{
									if ((nint)obj < array4.Length)
									{
										string text3 = array4[obj].Trim();
										if ((nint)obj < array4.Length)
										{
											array4[obj] = text3;
											obj++;
											continue;
										}
									}
									goto IL_0357;
								}
								if (array4.Length == 0)
								{
									goto IL_0357;
								}
								string text4 = array4[0];
								if (text4.Length > 0)
								{
									_003C_003E2__current = array4;
									_003C_003E1__state = 1;
									return true;
								}
							}
							else
							{
								_003Cheader_003E5__2 = false;
							}
						}
					}
					goto IL_0365;
				}
				_003C_003E7__wrap2 = null;
				return false;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
			}

			[DebuggerHidden]
			IEnumerator<string[]> IEnumerable<string[]>.GetEnumerator()
			{
				_003CReadCsv_003Ed__38 obj;
				if (_003C_003E1__state == -2)
				{
					int currentManagedThreadId = Environment.CurrentManagedThreadId;
					if (_003C_003El__initialThreadId == currentManagedThreadId)
					{
						_003C_003E1__state = 0;
						obj = this;
						goto IL_00cd;
					}
				}
				_003CReadCsv_003Ed__38 obj2 = new _003CReadCsv_003Ed__38(0)
				{
					_003C_003E1__state = 0
				};
				int currentManagedThreadId2 = Environment.CurrentManagedThreadId;
				obj2._003C_003El__initialThreadId = currentManagedThreadId2;
				obj = obj2;
				goto IL_00cd;
				IL_00cd:
				if (obj != null)
				{
					obj.resource = _003C_003E3__resource;
					return obj;
				}
				return (IEnumerator<string[]>)new NullReferenceException();
			}

			[DebuggerHidden]
			IEnumerator IEnumerable.GetEnumerator()
			{
				_003CReadCsv_003Ed__38 obj;
				if (_003C_003E1__state == -2)
				{
					int currentManagedThreadId = Environment.CurrentManagedThreadId;
					if (_003C_003El__initialThreadId == currentManagedThreadId)
					{
						_003C_003E1__state = 0;
						obj = this;
						goto IL_00cd;
					}
				}
				_003CReadCsv_003Ed__38 obj2 = new _003CReadCsv_003Ed__38(0)
				{
					_003C_003E1__state = 0
				};
				int currentManagedThreadId2 = Environment.CurrentManagedThreadId;
				obj2._003C_003El__initialThreadId = currentManagedThreadId2;
				obj = obj2;
				goto IL_00cd;
				IL_00cd:
				if (obj != null)
				{
					obj.resource = _003C_003E3__resource;
					return obj;
				}
				return (IEnumerator)new NullReferenceException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CSplitList_003Ed__39 : IEnumerable<string>, IEnumerable, IEnumerator<string>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private string _003C_003E2__current;

			private int _003C_003El__initialThreadId;

			private string list;

			public string _003C_003E3__list;

			private string[] _003C_003E7__wrap1;

			private int _003C_003E7__wrap2;

			string IEnumerator<string>.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			object IEnumerator.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			[DebuggerHidden]
			public _003CSplitList_003Ed__39(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
				int currentManagedThreadId = Environment.CurrentManagedThreadId;
				_003C_003El__initialThreadId = currentManagedThreadId;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_0031: Expected I4, but got I8
				//IL_00a1: Expected I4, but got I8
				//IL_018a: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					string[] array = list.Split(';');
					_003C_003E7__wrap1 = array;
					_003C_003E7__wrap2 = 0;
					goto IL_016d;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0167;
				}
				_003C_003E1__state = -1;
				goto IL_018a;
				IL_018a:
				int num = _003C_003E7__wrap2 + 1;
				_003C_003E7__wrap2 = num;
				goto IL_016d;
				IL_0167:
				return false;
				IL_016d:
				string[] array2 = _003C_003E7__wrap1;
				if (_003C_003E7__wrap2 < array2.Length)
				{
					string[] array3 = _003C_003E7__wrap1;
					int num2 = _003C_003E7__wrap2;
					if (_003C_003E7__wrap2 < array3.Length)
					{
						string text = array3[num2].Trim();
						if (text.Length > 0)
						{
							_003C_003E2__current = text;
							_003C_003E1__state = 1;
							return true;
						}
						goto IL_018a;
					}
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					return (byte)(int)ex != 0;
				}
				_003C_003E7__wrap1 = null;
				goto IL_0167;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
			}

			[DebuggerHidden]
			IEnumerator<string> IEnumerable<string>.GetEnumerator()
			{
				_003CSplitList_003Ed__39 obj;
				if (_003C_003E1__state == -2)
				{
					int currentManagedThreadId = Environment.CurrentManagedThreadId;
					if (_003C_003El__initialThreadId == currentManagedThreadId)
					{
						_003C_003E1__state = 0;
						obj = this;
						goto IL_00cd;
					}
				}
				_003CSplitList_003Ed__39 obj2 = new _003CSplitList_003Ed__39(0)
				{
					_003C_003E1__state = 0
				};
				int currentManagedThreadId2 = Environment.CurrentManagedThreadId;
				obj2._003C_003El__initialThreadId = currentManagedThreadId2;
				obj = obj2;
				goto IL_00cd;
				IL_00cd:
				if (obj != null)
				{
					obj.list = _003C_003E3__list;
					return obj;
				}
				return (IEnumerator<string>)new NullReferenceException();
			}

			[DebuggerHidden]
			IEnumerator IEnumerable.GetEnumerator()
			{
				_003CSplitList_003Ed__39 obj;
				if (_003C_003E1__state == -2)
				{
					int currentManagedThreadId = Environment.CurrentManagedThreadId;
					if (_003C_003El__initialThreadId == currentManagedThreadId)
					{
						_003C_003E1__state = 0;
						obj = this;
						goto IL_00cd;
					}
				}
				_003CSplitList_003Ed__39 obj2 = new _003CSplitList_003Ed__39(0)
				{
					_003C_003E1__state = 0
				};
				int currentManagedThreadId2 = Environment.CurrentManagedThreadId;
				obj2._003C_003El__initialThreadId = currentManagedThreadId2;
				obj = obj2;
				goto IL_00cd;
				IL_00cd:
				if (obj != null)
				{
					obj.list = _003C_003E3__list;
					return obj;
				}
				return (IEnumerator)new NullReferenceException();
			}
		}

		public const int MaxLevel = 4;

		public static readonly float[] LevelAffection = new float[4] { 0f, 10f, 20f, 30f };

		public const int PublicParts = 3;

		public const int Hand = 0;

		public const int Shoulder = 1;

		public const int Back = 2;

		public const int Chest = 3;

		public const int Thigh = 4;

		public const int Butt = 5;

		public const int Pussy = 6;

		public const int Foot = 7;

		public static readonly string[] PartKeys = new string[8] { "hand", "shoulder", "back", "chest", "thigh", "butt", "pussy", "foot" };

		public const string MassageWhat = "massage";

		[CompilerGenerated]
		private static Action m_Changed;

		private static Dictionary<string, Contact> _contacts;

		private static List<LifeEvent> _lifeEvents;

		private static PlayerData Player
		{
			get
			{
				if (!(DataManager.instance != null))
				{
					return null;
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					return instance.nowPlayer;
				}
				return (PlayerData)(object)new NullReferenceException();
			}
		}

		private unsafe static Dictionary<string, Contact> Contacts
		{
			get
			{
				//IL_0035: Expected Obj, but got Ref
				//IL_010a: Expected Obj, but got I
				//IL_0199: Expected Obj, but got I
				//IL_01f2: Expected Obj, but got Ref
				//IL_0528: Expected Obj, but got I
				//IL_03df: Expected Obj, but got I
				if (_contacts == null)
				{
					Dictionary<string, Contact> contacts = new Dictionary<string, Contact>();
					_contacts = contacts;
					IEnumerable<string[]> enumerable = ReadCsv("HStatusContacts");
					if (enumerable == null)
					{
						return (Dictionary<string, Contact>)(object)new NullReferenceException();
					}
					((Dictionary<string, Contact>)null)[(string)(object)typeof(IEnumerable<string[]>)] = (Contact)enumerable;
					Contact contact = default;
					object obj = (object)(&contact);
					Dictionary<object, object> dictionary = null;
					object obj2 = default;
					object obj3 = default;
					Contact contact3 = default;
					object obj6 = default;
					string text2 = default;
					while (true)
					{
						if (contact != null)
						{
							((Dictionary<string, Contact>)null)[(string)(object)typeof(IEnumerator)] = contact;
							if (obj2 == null)
							{
								break;
							}
							bool flag = contact == null;
							dictionary = null;
							if (!flag)
							{
								((Dictionary<string, Contact>)null)[(string)(object)typeof(IEnumerator<string[]>)] = contact;
								Contact contact2 = new Contact();
								if (obj3 != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+18]");
									string text;
									if ((nint)0 > (nint)2)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+30]");
										text = (string)0;
									}
									else
									{
										text = "";
									}
									if (contact2 != null)
									{
										contact2.by = text;
										List<int> list = new List<int>();
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+18]");
										string list2;
										if ((nint)0 > (nint)1)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+18]");
											if ((nint)0 <= (nint)1)
											{
												throw new IndexOutOfRangeException();
											}
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+28]");
											list2 = (string)0;
										}
										else
										{
											list2 = "";
										}
										IEnumerable<string> enumerable2 = SplitList(list2);
										if (enumerable2 != null)
										{
											((Dictionary<string, Contact>)null)[(string)(object)typeof(IEnumerable<string>)] = (Contact)enumerable2;
											object obj4 = (object)(&contact3);
											object obj5 = null;
											while (true)
											{
												if (contact3 != null)
												{
													((Dictionary<string, Contact>)null)[(string)(object)typeof(IEnumerator)] = contact3;
													if (obj6 == null)
													{
														break;
													}
													bool flag2 = contact3 == null;
													obj5 = null;
													if (!flag2)
													{
														((Dictionary<string, Contact>)null)[(string)(object)typeof(IEnumerator<string>)] = contact3;
														if (text2 != "lips")
														{
															if (!(text2 != "tongue"))
															{
																contact2.tongue = true;
																continue;
															}
															int num = Array.IndexOf((object[])PartKeys, (object)text2);
															if (num < 0)
															{
																string[] array = new string[5];
																if (array == null)
																{
																	throw new NullReferenceException();
																}
																if (array.Length <= 0)
																{
																	throw new IndexOutOfRangeException();
																}
																array[0] = "[HStatus] HStatusContacts.csv: unknown part '";
																if (array.Length <= 1)
																{
																	throw new IndexOutOfRangeException();
																}
																array[1] = text2;
																if (array.Length <= 2)
																{
																	throw new IndexOutOfRangeException();
																}
																array[2] = "' (";
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+18]");
																if ((nint)0 <= (nint)0)
																{
																	throw new IndexOutOfRangeException();
																}
																if (array.Length <= 3)
																{
																	throw new IndexOutOfRangeException();
																}
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+20]");
																array[3] = (string)0;
																if (array.Length <= 4)
																{
																	throw new IndexOutOfRangeException();
																}
																array[4] = ")";
																string message = string.Concat(array);
																Debug.LogWarning(message);
															}
															else
															{
																if (list == null)
																{
																	throw new NullReferenceException();
																}
																list.Add(num);
															}
														}
														else
														{
															contact2.lips = true;
														}
														continue;
													}
													throw new NullReferenceException();
												}
												throw new NullReferenceException();
											}
											if (obj4 != null)
											{
												((Dictionary<string, Contact>)null)[(string)(object)typeof(IDisposable)] = (Contact)obj4;
											}
											if (list != null)
											{
												int[] parts = list.ToArray();
												contact2.parts = parts;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+18]");
												if ((nint)0 > (nint)0)
												{
													if (_contacts != null)
													{
														Dictionary<string, Contact> contacts2 = _contacts;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v449 @ rax_v32+20]");
														((Dictionary<object, object>)(object)contacts2)[(object)0] = contact2;
														continue;
													}
													throw new NullReferenceException();
												}
												throw new IndexOutOfRangeException();
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					if (obj != null)
					{
						((Dictionary<string, Contact>)null)[(string)(object)typeof(IDisposable)] = (Contact)obj;
					}
				}
				return _contacts;
			}
		}

		private unsafe static List<LifeEvent> LifeEvents
		{
			get
			{
				//IL_002b: Expected Obj, but got Ref
				//IL_012f: Expected Obj, but got I
				//IL_017c: Expected Obj, but got I
				//IL_019f: Expected Obj, but got I
				//IL_01bf: Expected Obj, but got Ref
				//IL_0410: Unknown result type (might be due to invalid IL or missing references)
				//IL_0415: Expected Obj, but got Unknown
				//IL_0459: Unknown result type (might be due to invalid IL or missing references)
				//IL_045e: Expected Ref, but got Unknown
				//IL_047c: Expected Obj, but got I
				//IL_04ec: Expected Obj, but got I
				//IL_058a: Expected Obj, but got I
				if (_lifeEvents == null)
				{
					List<LifeEvent> lifeEvents = new List<LifeEvent>();
					_lifeEvents = lifeEvents;
					IEnumerable<string[]> enumerable = ReadCsv("HStatusLifeEvents");
					if (enumerable == null)
					{
						return (List<LifeEvent>)(object)new NullReferenceException();
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					object obj2 = default;
					object obj = (object)(&obj2);
					int result = 0;
					int result2 = 0;
					List<LifeEvent> list = null;
					object obj3 = default;
					object obj4 = default;
					object obj6 = default;
					object obj8 = default;
					object obj9 = default;
					while (true)
					{
						LifeEvent lifeEvent;
						int min;
						if (obj2 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							if (obj3 == null)
							{
								break;
							}
							bool flag = obj2 == null;
							list = null;
							if (!flag)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
								bool flag2 = obj4 == null;
								list = null;
								if (!flag2)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+18]");
									bool flag3 = (nint)0 < (nint)3;
									list = null;
									if (flag3)
									{
										continue;
									}
									lifeEvent = new LifeEvent();
									bool flag4 = lifeEvent == null;
									list = (List<LifeEvent>)(object)lifeEvent;
									if (!flag4)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+20]");
										lifeEvent.id = (string)0;
										List<int> list2 = new List<int>();
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+18]");
										if ((nint)0 > (nint)1)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+28]");
											IEnumerable<string> enumerable2 = SplitList((string)0);
											bool flag5 = enumerable2 == null;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+28]");
											list = (List<LifeEvent>)0;
											if (!flag5)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
												object obj5 = (object)(&obj6);
												object obj7 = null;
												while (true)
												{
													if (obj6 != null)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
														if (obj8 == null)
														{
															break;
														}
														bool flag6 = obj6 == null;
														obj7 = null;
														if (!flag6)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
															int num = Array.IndexOf(PartKeys, obj9);
															if (num < 0)
															{
																string[] array = new string[5];
																if (array == null)
																{
																	throw new NullReferenceException();
																}
																if (array.Length <= 0)
																{
																	throw new IndexOutOfRangeException();
																}
																array[0] = "[HStatus] HStatusLifeEvents.csv: unknown part '";
																if (array.Length <= 1)
																{
																	throw new IndexOutOfRangeException();
																}
																array[1] = (string)obj9;
																if (array.Length <= 2)
																{
																	throw new IndexOutOfRangeException();
																}
																array[2] = "' (";
																if (array.Length <= 3)
																{
																	throw new IndexOutOfRangeException();
																}
																array[3] = lifeEvent.id;
																if (array.Length <= 4)
																{
																	throw new IndexOutOfRangeException();
																}
																array[4] = ")";
																string message = string.Concat(array);
																Debug.LogWarning(message);
															}
															else
															{
																if (list2 == null)
																{
																	throw new NullReferenceException();
																}
																list2.Add(num);
															}
															continue;
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												bool flag7 = obj5 == null;
												object obj10 = null;
												if (!flag7)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
													obj10 = null;
												}
												bool flag8 = list2 == null;
												list = (List<LifeEvent>)obj10;
												if (!flag8)
												{
													int[] parts = list2.ToArray();
													lifeEvent.parts = parts;
													obj7 = lifeEvent + 24;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+18]");
													if ((nint)0 > (nint)2)
													{
														CultureInfo invariantCulture = CultureInfo.InvariantCulture;
														ref float result3 = ref *(float*)(lifeEvent + 32);
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+30]");
														bool flag9 = float.TryParse((string)0, NumberStyles.Float, invariantCulture, out result3);
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+18]");
														if ((nint)0 > (nint)3)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+18]");
															if ((nint)0 <= (nint)3)
															{
																throw new IndexOutOfRangeException();
															}
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+38]");
															if (int.TryParse((string)0, out result2))
															{
																bool flag10 = result2 >= 1;
																min = result2;
																if (!flag10)
																{
																	min = 1;
																}
																goto IL_085e;
															}
														}
														min = 1;
														goto IL_085e;
													}
													throw new IndexOutOfRangeException();
												}
												throw new NullReferenceException();
											}
											throw new NullReferenceException();
										}
										throw new IndexOutOfRangeException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
						IL_085e:
						lifeEvent.min = min;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+18]");
						int max;
						if ((nint)0 > (nint)4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+18]");
							if ((nint)0 <= (nint)4)
							{
								throw new IndexOutOfRangeException();
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v365 @ rax_v32+40]");
							if (int.TryParse((string)0, out result))
							{
								max = lifeEvent.min;
								if (lifeEvent.min <= result)
								{
									max = result;
								}
								goto IL_0893;
							}
						}
						max = lifeEvent.min;
						goto IL_0893;
						IL_0893:
						lifeEvent.max = max;
						list = _lifeEvents;
						if (_lifeEvents != null)
						{
							_lifeEvents.Add(lifeEvent);
							continue;
						}
						throw new NullReferenceException();
					}
					if (obj != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					}
				}
				return _lifeEvents;
			}
		}

		public static event Action Changed
		{
			[CompilerGenerated]
			add
			{
				//IL_004f: Expected I, but got Obj
				//IL_0098: Expected Obj, but got I
				Delegate obj = HStatus.m_Changed;
				Delegate obj5 = default;
				while (true)
				{
					Delegate obj2 = Delegate.Combine(obj, value);
					bool flag = (object)obj2 == null;
					Delegate obj3 = null;
					if (!flag)
					{
						bool flag2 = (object)obj2.GetType() != typeof(Action);
						obj3 = null;
						if (!flag2)
						{
							obj3 = obj2;
						}
						if ((object)obj3 == null)
						{
							break;
						}
					}
					nint num = (nint)typeof(HStatus);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<WRMY.Lobby.HStatus>)+B8]");
					object obj4 = (nint)0 + (nint)16;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag3 = (object)obj5 != obj;
					obj = obj5;
					if (!flag3)
					{
						return;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
			[CompilerGenerated]
			remove
			{
				//IL_004f: Expected I, but got Obj
				//IL_0098: Expected Obj, but got I
				Delegate obj = HStatus.m_Changed;
				Delegate obj5 = default;
				while (true)
				{
					Delegate obj2 = Delegate.Remove(obj, value);
					bool flag = (object)obj2 == null;
					Delegate obj3 = null;
					if (!flag)
					{
						bool flag2 = (object)obj2.GetType() != typeof(Action);
						obj3 = null;
						if (!flag2)
						{
							obj3 = obj2;
						}
						if ((object)obj3 == null)
						{
							break;
						}
					}
					nint num = (nint)typeof(HStatus);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<WRMY.Lobby.HStatus>)+B8]");
					object obj4 = (nint)0 + (nint)16;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag3 = (object)obj5 != obj;
					obj = obj5;
					if (!flag3)
					{
						return;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
		}

		public static int Level(PlayerData p)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804EC260");
			object obj = default;
			int result;
			if (obj == null)
			{
				if (p != null)
				{
					Ensure(p);
					result = p.hsSecurity;
					if (p.hsSecurity >= 1)
					{
						if (p.hsSecurity > 4)
						{
							goto IL_0084;
						}
						goto IL_00c2;
					}
				}
				return 1;
			}
			goto IL_0084;
			IL_00c2:
			return result;
			IL_0084:
			result = 4;
			goto IL_00c2;
		}

		public static int LevelFor(float affection)
		{
			//IL_00c8: Expected I4, but got Obj
			int num = 1;
			int num2 = 1;
			while (true)
			{
				float[] levelAffection = LevelAffection;
				if (num2 >= levelAffection.Length)
				{
					return num;
				}
				float[] levelAffection2 = LevelAffection;
				if (num2 >= levelAffection2.Length)
				{
					break;
				}
				int num3 = num2 + 1;
				if (affection < levelAffection2[num2])
				{
					num3 = num;
				}
				num2++;
				num = num3;
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (int)ex;
		}

		public static void Ensure(PlayerData p)
		{
			//IL_02a4: Expected Obj, but got I4
			//IL_0346: Unknown result type (might be due to invalid IL or missing references)
			//IL_034b: Expected Obj, but got Unknown
			if (p == null)
			{
				return;
			}
			if (p.hsTouchCount != null)
			{
				int[] hsTouchCount = p.hsTouchCount;
				string[] partKeys = PartKeys;
				if (hsTouchCount.Length == partKeys.Length)
				{
					goto IL_0694;
				}
			}
			p.hsTouchCount = new int[8] { 62000, 154, 35, 12, 41, 7, 0, 23 };
			goto IL_0694;
			IL_0446:
			if (p.hsVersion < 1)
			{
				p.hsVersion = 1;
				p.orgasms = 1;
				bool flag = p.nippleMasturbationCount <= 2;
				int nippleMasturbationCount = 2;
				if (!flag)
				{
					nippleMasturbationCount = p.nippleMasturbationCount;
				}
				p.nippleMasturbationCount = nippleMasturbationCount;
				if (p.hsSecurity < 1)
				{
					p.hsSecurity = 1;
				}
				if (p.hsSecurity < 4 && p.eroUnlocked != null)
				{
					bool flag2 = ((List<object>)(object)p.eroUnlocked).Remove((object)"h_status1");
				}
				if (p.eroNoticePending != null)
				{
					bool flag3 = ((List<object>)(object)p.eroNoticePending).Remove((object)"h_status1");
				}
			}
			if (p.hsVersion >= 2)
			{
				return;
			}
			string[] hsTouchWhat = p.hsTouchWhat;
			p.hsVersion = 2;
			if (string.IsNullOrEmpty(hsTouchWhat[2]))
			{
				int[] hsTouchMonth = p.hsTouchMonth;
				if (hsTouchMonth[2] == 0)
				{
					hsTouchMonth[2] = 6;
					int[] hsTouchDay = p.hsTouchDay;
					hsTouchDay[2] = 7;
					string[] hsTouchWhat2 = p.hsTouchWhat;
					hsTouchWhat2[2] = "zipper";
				}
			}
			return;
			IL_06f4:
			if (p.hsTouchWhat != null)
			{
				string[] hsTouchWhat3 = p.hsTouchWhat;
				string[] partKeys2 = PartKeys;
				if (hsTouchWhat3.Length == partKeys2.Length)
				{
					goto IL_0724;
				}
			}
			p.hsTouchWhat = new string[8] { "handshake", "manager", "zipper", "stylist", "trainer", "member", "", "taping" };
			goto IL_0724;
			IL_0724:
			if (p.hsTouchYear != null)
			{
				int[] hsTouchYear = p.hsTouchYear;
				string[] partKeys3 = PartKeys;
				if (hsTouchYear.Length == partKeys3.Length)
				{
					goto IL_036a;
				}
			}
			string[] partKeys4 = PartKeys;
			int[] hsTouchYear2 = new int[partKeys4.Length];
			p.hsTouchYear = hsTouchYear2;
			object obj = 0;
			while (true)
			{
				string[] partKeys5 = PartKeys;
				if ((nint)obj >= partKeys5.Length)
				{
					break;
				}
				string[] hsTouchWhat4 = p.hsTouchWhat;
				int[] hsTouchYear3 = p.hsTouchYear;
				int num = ((!(hsTouchWhat4[obj] == "massage")) ? 1 : p.currentYear);
				object obj2 = obj + 1;
				hsTouchYear3[obj] = num;
				obj = obj2;
			}
			goto IL_036a;
			IL_0694:
			if (p.hsTouchMonth != null)
			{
				int[] hsTouchMonth2 = p.hsTouchMonth;
				string[] partKeys6 = PartKeys;
				if (hsTouchMonth2.Length == partKeys6.Length)
				{
					goto IL_06c4;
				}
			}
			p.hsTouchMonth = new int[8] { 4, 6, 6, 5, 6, 3, 0, 5 };
			goto IL_06c4;
			IL_036a:
			if (p.hsCumCount != null)
			{
				int[] hsCumCount = p.hsCumCount;
				if (hsCumCount.Length == 4)
				{
					goto IL_03d8;
				}
			}
			int[] hsCumCount2 = new int[4];
			p.hsCumCount = hsCumCount2;
			goto IL_03d8;
			IL_03d8:
			if (p.hsCumMl != null)
			{
				int[] hsCumMl = p.hsCumMl;
				if (hsCumMl.Length == 4)
				{
					goto IL_0446;
				}
			}
			int[] hsCumMl2 = new int[4];
			p.hsCumMl = hsCumMl2;
			goto IL_0446;
			IL_06c4:
			if (p.hsTouchDay != null)
			{
				int[] hsTouchDay2 = p.hsTouchDay;
				string[] partKeys7 = PartKeys;
				if (hsTouchDay2.Length == partKeys7.Length)
				{
					goto IL_06f4;
				}
			}
			p.hsTouchDay = new int[8] { 12, 10, 7, 28, 3, 2, 0, 30 };
			goto IL_06f4;
		}

		public static void NotifyChanged()
		{
			Action changed = HStatus.m_Changed;
			if (HStatus.m_Changed != null)
			{
				IntPtr invoke_impl = ((Delegate)changed).invoke_impl;
				IntPtr method = ((Delegate)changed).method;
				IntPtr method_code = ((Delegate)changed).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v53 @ rax_v5 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		public static void OnMassageTouch(string pose, string key, string massagePart)
		{
			Dictionary<string, Contact> contacts = Contacts;
			string key2 = pose + "/" + key;
			bool flag = ((Dictionary<object, object>)(object)contacts).TryGetValue((object)key2, out object value);
			int basePart = PartFromMassage(massagePart);
			Apply(basePart, (Contact)value);
		}

		public static void OnActionContact(string key, string pairKey = null)
		{
			//IL_00d0: Expected I4, but got I8
			bool flag = string.IsNullOrEmpty(pairKey);
			object value = null;
			if (!flag)
			{
				Dictionary<string, Contact> contacts = Contacts;
				bool flag2 = ((Dictionary<object, object>)(object)contacts).TryGetValue((object)pairKey, out value);
			}
			bool flag3 = false;
			object c = null;
			if (!flag3)
			{
				if (string.IsNullOrEmpty(key))
				{
					return;
				}
				Dictionary<string, Contact> contacts2 = Contacts;
				if (!((Dictionary<object, object>)(object)contacts2).TryGetValue((object)key, out value))
				{
					return;
				}
				c = null;
			}
			Apply(-1, (Contact)c);
		}

		public static int PartFromMassage(string part)
		{
			//IL_00fa: Expected I4, but got I8
			//IL_02fd: Expected I4, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EB4]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
			object obj = default;
			if ((nint)obj > 1538531746)
			{
				if ((long)obj > 2554875734L)
				{
					if ((long)obj == 2986744317L)
					{
						if (part == "shoulder")
						{
							return 1;
						}
					}
					else if ((long)obj == 3388227075L && part == "waist")
					{
						goto IL_025c;
					}
				}
				else if ((nint)obj == 1744782184)
				{
					if (part == "butt")
					{
						return 5;
					}
				}
				else if ((long)obj == 2554875734L && part == "chest")
				{
					return 3;
				}
			}
			else if ((nint)obj > 1063971127)
			{
				if ((nint)obj == 1433659978)
				{
					if (part == "groin")
					{
						return 6;
					}
				}
				else if ((nint)obj == 1538531746 && part == "back")
				{
					goto IL_025c;
				}
			}
			else if ((nint)obj == 946808757)
			{
				if (part == "arm")
				{
					return 0;
				}
			}
			else if ((nint)obj == 1063971127)
			{
				bool flag = part == "leg";
				bool flag2 = !flag;
				int result = -1;
				if (!flag2)
				{
					result = 4;
				}
				return result;
			}
			return -1;
			IL_025c:
			return 2;
		}

		private static void Apply(int basePart, Contact c)
		{
			//IL_0138: Expected Obj, but got I4
			//IL_0141: Expected Obj, but got I4
			//IL_01b6: Unknown result type (might be due to invalid IL or missing references)
			//IL_01bb: Expected Obj, but got Unknown
			if (!(DataManager.instance != null))
			{
				return;
			}
			DataManager instance = DataManager.instance;
			if (instance.nowPlayer == null || (basePart < 0 && c == null))
			{
				return;
			}
			Ensure(instance.nowPlayer);
			bool flag = basePart < 0;
			string text = null;
			if (!flag)
			{
				Touch(instance.nowPlayer, basePart, "massage", 1);
				int num = 1;
				text = "massage";
			}
			if (c != null)
			{
				int[] parts = c.parts;
				object obj = 0;
				object obj2 = 0;
				while ((nint)obj2 < parts.Length)
				{
					if (parts[obj] != basePart)
					{
						Touch(instance.nowPlayer, parts[obj], "massage", 1);
						int num = 1;
						text = "massage";
					}
					obj++;
					obj2 = obj;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EB7]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				bool flag2 = c.by != "lips";
				string text2 = null;
				if (flag2)
				{
					bool flag3 = c.by != "tongue";
					text2 = null;
					if (flag3)
					{
						bool flag4 = c.by == "cock";
						bool flag5 = !flag4;
						text2 = null;
						text = null;
						if (flag5)
						{
							goto IL_03a0;
						}
					}
				}
				if (c.lips)
				{
					Kiss(instance.nowPlayer, deep: false, c.by);
					int num = 0;
					text2 = c.by;
				}
				bool flag6 = !c.tongue;
				text = text2;
				if (!flag6)
				{
					Kiss(instance.nowPlayer, deep: true, c.by);
					int num = 0;
					text = c.by;
				}
			}
			goto IL_03a0;
			IL_03a0:
			Action changed = HStatus.m_Changed;
			if (HStatus.m_Changed != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v333.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		private static void Touch(PlayerData p, int i, string what, int amount)
		{
			//IL_0032: Expected I8, but got I4
			//IL_0040: Expected I8, but got I4
			//IL_005a: Expected I4, but got I8
			int[] hsTouchCount = p.hsTouchCount;
			long val = hsTouchCount[i] + amount;
			long num = Math.Min(2147483647L, val);
			hsTouchCount[i] = (int)num;
			int[] hsTouchMonth = p.hsTouchMonth;
			hsTouchMonth[i] = p.currentMonth;
			int[] hsTouchDay = p.hsTouchDay;
			hsTouchDay[i] = p.currentDay;
			int[] hsTouchYear = p.hsTouchYear;
			hsTouchYear[i] = p.currentYear;
			string[] hsTouchWhat = p.hsTouchWhat;
			hsTouchWhat[i] = what;
		}

		public static bool IsKissBy(string by)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EB7]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (by != "lips" && by != "tongue")
			{
				return by == "cock";
			}
			return true;
		}

		private static void Kiss(PlayerData p, bool deep, string by)
		{
			if (!deep)
			{
				if (p.hsKissCount < 2147483647)
				{
					int hsKissCount = p.hsKissCount + 1;
					p.hsKissCount = hsKissCount;
				}
				p.hsKissRecentWhat = by;
				p.hsKissRecentYear = p.currentYear;
				p.hsKissRecentMonth = p.currentMonth;
				p.hsKissRecentDay = p.currentDay;
				return;
			}
			if (p.hsDeepKissCount <= 0 || string.IsNullOrEmpty(p.hsDeepKissFirstWhat))
			{
				p.hsDeepKissFirstWhat = by;
				p.hsDeepKissFirstYear = p.currentYear;
				p.hsDeepKissFirstMonth = p.currentMonth;
				p.hsDeepKissFirstDay = p.currentDay;
			}
			if (p.hsDeepKissCount < 2147483647)
			{
				int hsDeepKissCount = p.hsDeepKissCount + 1;
				p.hsDeepKissCount = hsDeepKissCount;
			}
			p.hsDeepKissRecentWhat = by;
			p.hsDeepKissRecentYear = p.currentYear;
			p.hsDeepKissRecentMonth = p.currentMonth;
			p.hsDeepKissRecentDay = p.currentDay;
		}

		public unsafe static void OnNewDay(PlayerData p)
		{
			//IL_004a: Expected Obj, but got I4
			//IL_0068: Expected VT, but got Ref
			//IL_0086: Expected Obj, but got I
			//IL_00a5: Expected VT, but got Ref
			//IL_00fa: Expected VT, but got I4
			//IL_0139: Expected VT, but got F4
			//IL_0196: Expected Obj, but got I
			//IL_01b6: Expected Obj, but got I4
			//IL_01cb: Expected VT, but got I
			//IL_02ad: Expected VT, but got I
			//IL_0251: Expected Obj, but got I
			//IL_025a: Unknown result type (might be due to invalid IL or missing references)
			//IL_025f: Expected Obj, but got Unknown
			//IL_0270: Expected Obj, but got I
			//IL_0288: Expected I4, but got Obj
			//IL_0316: Expected I, but got Obj
			//IL_03a1: Expected Obj, but got I4
			//IL_03ee: Expected I, but got Obj
			//IL_0479: Expected Obj, but got I4
			//IL_0482: Unknown result type (might be due to invalid IL or missing references)
			//IL_0487: Expected VT, but got Unknown
			//IL_04bc: Expected I, but got Obj
			//IL_04f5: Expected VT, but got I
			//IL_055f: Expected Obj, but got I
			//IL_056f: Expected VT, but got I
			//IL_0587: Invalid comparison between VT and I4
			//IL_05a3: Expected I, but got Obj
			//IL_061e: Expected Obj, but got VT
			//IL_064b: Expected VT, but got F4
			//IL_0650: Expected I, but got Obj
			//IL_0659: Expected Obj, but got I4
			if (p == null)
			{
				return;
			}
			Ensure(p);
			List<LifeEvent> lifeEvents = LifeEvents;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			float num2 = default;
			float num = num2;
			List<object>.Enumerator enumerator2 = default;
			List<object>.Enumerator enumerator = enumerator2;
			nint num3 = 0;
			object obj = 0;
			List<object>.Enumerator enumerator3 = default;
			int num6 = default;
			int num8 = default;
			object obj7 = default;
			int num12 = default;
			int num14 = default;
			object obj8 = default;
			int num16 = default;
			object obj9 = default;
			List<object>.Enumerator enumerator6 = default;
			List<object>.Enumerator enumerator7 = default;
			object obj10 = default;
			List<object>.Enumerator enumerator8 = default;
			int num7;
			int num9;
			while (true)
			{
				if (enumerator3.MoveNext())
				{
					bool flag = num2 == 0f;
					List<object>.Enumerator enumerator4 = (List<object>.Enumerator)(&enumerator3);
					if (!flag)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+18]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+18]");
						bool flag2 = (nint)0 == 0;
						enumerator4 = (List<object>.Enumerator)(&enumerator3);
						if (!flag2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v351 @ rax_v51+18]");
							if ((nint)0 == 0)
							{
								continue;
							}
							float value = UnityEngine.Random.value;
							bool flag3 = num2 == 0f;
							enumerator4 = (List<object>.Enumerator)0;
							if (!flag3)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+20]");
								num = 0f / 365f;
								bool flag4 = !(value < num);
								enumerator = (List<object>.Enumerator)value;
								if (flag4)
								{
									continue;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+28]");
								int maxExclusive = (int)((nint)0 + (nint)1);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+24]");
								int num4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+24]");
								int amount = UnityEngine.Random.Range(0, maxExclusive);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+18]");
								object obj3 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+18]");
								bool flag5 = (nint)0 == 0;
								object obj4 = 0;
								string text = null;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+24]");
								enumerator4 = (List<object>.Enumerator)0;
								if (!flag5)
								{
									while (true)
									{
										object obj5 = obj4;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ rsi_v18+18]");
										if ((nint)obj5 >= 0)
										{
											break;
										}
										object obj6 = obj4;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ rsi_v18+18]");
										if ((nint)obj6 < 0)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ rsi_v18+20+v286 @ rdi_v19*4]");
											nint num5 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+10]");
											Touch(p, (int)num5, (string)0, amount);
											obj4++;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+10]");
											text = (string)0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ rsi_v18+20+v286 @ rdi_v19*4]");
											maxExclusive = 0;
											num4 = (int)p;
											continue;
										}
										throw new IndexOutOfRangeException();
									}
									object[] array = new object[4];
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
									enumerator4 = (List<object>.Enumerator)0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
									if (array != null)
									{
										bool flag6 = num6 == 0;
										num7 = (int)(&num8);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
										num9 = 0;
										if (!flag6)
										{
											nint num10 = (nint)array;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1097 @ rdx_v49 (Il2CppClass<System.Object[]>)+40]");
											num7 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											bool flag7 = obj7 == null;
											num9 = num6;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1097 @ rdx_v49 (Il2CppClass<System.Object[]>)+40]");
											maxExclusive = 0;
											num4 = num6;
											if (flag7)
											{
												break;
											}
										}
										if (array.Length > 0)
										{
											array[0] = num6;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
											int num11 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
											bool flag8 = num12 == 0;
											int num13 = (int)(&num14);
											if (!flag8)
											{
												nint num15 = (nint)array;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1126 @ rdx_v47 (Il2CppClass<System.Object[]>)+40]");
												num13 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
												bool flag9 = obj8 == null;
												num11 = num12;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1126 @ rdx_v47 (Il2CppClass<System.Object[]>)+40]");
												num7 = 0;
												num9 = num12;
												if (flag9)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
													num13 = 0;
													num11 = num16;
													throw num16;
												}
											}
											if (array.Length > 1)
											{
												array[1] = num12;
												List<object>.Enumerator enumerator5 = (List<object>.Enumerator)(array + 40);
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+10]");
												bool flag10 = (nint)0 == 0;
												int num17 = num12;
												if (!flag10)
												{
													nint num18 = (nint)array;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1151 @ rdx_v45 (Il2CppClass<System.Object[]>)+40]");
													num17 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													bool flag11 = obj9 == null;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+10]");
													enumerator5 = (List<object>.Enumerator)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1151 @ rdx_v45 (Il2CppClass<System.Object[]>)+40]");
													num13 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+10]");
													num11 = 0;
													if (flag11)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														num17 = 0;
														enumerator5 = enumerator6;
														throw enumerator6;
													}
												}
												if (array.Length > 2)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ stack_-68 (System.Single)+10]");
													array[2] = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
													enumerator4 = (List<object>.Enumerator)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
													if (enumerator7 != (List<object>.Enumerator)(object)0)
													{
														nint num19 = (nint)array;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1180 @ rdx_v43 (Il2CppClass<System.Object[]>)+40]");
														num17 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
														bool flag12 = obj10 == null;
														enumerator4 = enumerator7;
														enumerator5 = enumerator7;
														if (flag12)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
															throw enumerator8;
														}
													}
													if (array.Length > 3)
													{
														array[3] = enumerator7;
														string message = string.Format("[HStatus] {0}/{1}: {2} +{3}", array);
														Debug.Log(message);
														enumerator = (List<object>.Enumerator)value;
														num3 = unchecked((nint)null);
														obj = 1;
														continue;
													}
													throw new IndexOutOfRangeException();
												}
												throw new IndexOutOfRangeException();
											}
											throw new IndexOutOfRangeException();
										}
										throw new IndexOutOfRangeException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				((List<LifeEvent>.Enumerator*)(&enumerator3))->Dispose();
				if (obj != null)
				{
					Action changed = HStatus.m_Changed;
					if (HStatus.m_Changed != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v127.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
				}
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
			num7 = 0;
			int num20 = default;
			num9 = num20;
			throw num20;
		}

		[IteratorStateMachine(typeof(_003CReadCsv_003Ed__38))]
		private static IEnumerable<string[]> ReadCsv(string resource)
		{
			//IL_0045: Expected I4, but got I8
			_003CReadCsv_003Ed__38 obj = new _003CReadCsv_003Ed__38(0);
			obj._003C_003E1__state = -2;
			int currentManagedThreadId = Environment.CurrentManagedThreadId;
			obj._003C_003El__initialThreadId = currentManagedThreadId;
			obj._003C_003E3__resource = resource;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CSplitList_003Ed__39))]
		private static IEnumerable<string> SplitList(string list)
		{
			//IL_0045: Expected I4, but got I8
			_003CSplitList_003Ed__39 obj = new _003CSplitList_003Ed__39(0);
			obj._003C_003E1__state = -2;
			int currentManagedThreadId = Environment.CurrentManagedThreadId;
			obj._003C_003El__initialThreadId = currentManagedThreadId;
			obj._003C_003E3__list = list;
			return obj;
		}
	}
}
