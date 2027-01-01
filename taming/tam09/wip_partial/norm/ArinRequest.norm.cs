using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Events;
using UnityEngine.UI;

using Object = UnityEngine.Object;
public class ArinRequest : MonoBehaviour
{
	private class Entry
	{
		public string part;

		public int wanted;

		public int shown;

		public int played;

		public Text text;
	}

	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Predicate<Entry> _003C_003E9__109_0;

		public static Converter<Entry, (string part, int wanted)> _003C_003E9__109_1;

		public static Converter<Entry, string> _003C_003E9__156_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal bool _003CJudge_003Eb__109_0(Entry e)
		{
			if (e != null)
			{
				object obj = e.played - e.wanted;
				return obj == null;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		internal unsafe (string, int) _003CJudge_003Eb__109_1(Entry e)
		{
			IntPtr intPtr = default;
			if (intPtr != (IntPtr)0)
			{
				_003C_003Ec obj = (_003C_003Ec)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+10]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+18]");
				System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)this, ((string)num, 0));
				return ((string, int))this;
			}
			NullReferenceException ex = new NullReferenceException();
			return ((string, int))ex;
		}

		internal string _003CRequestList_003Eb__156_0(Entry e)
		{
			if (e != null)
			{
				string key = "part_" + e.part;
				return LanguageManager.GetText(key);
			}
			return (string)(object)new NullReferenceException();
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass151_0
	{
		public string current;

		public List<string> parts;

		internal bool _003CGenerate_003Eb__0((string part, int count) o)
		{
			if (parts != null)
			{
				bool flag = ((List<object>)(object)parts).Contains((object)o);
				if (!flag)
				{
					return flag;
				}
				return HasUnlockedAction(current, (string)o);
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass152_0
	{
		public Dictionary<string, float> order;

		internal int _003CGenerate_003Eb__0(string x, string y)
		{
			if (order != null)
			{
				float num = ((Dictionary<object, float>)(object)order)[(object)x];
				if (order != null)
				{
					float value = ((Dictionary<object, float>)(object)order)[(object)y];
					float num2 = default;
					return num2.CompareTo(value);
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass153_0
	{
		public string pose;

		public List<string> parts;

		internal bool _003CCanRepeat_003Eb__0((string part, int count) o)
		{
			if (parts != null)
			{
				if (((List<object>)(object)parts).Contains((object)o))
				{
					if ((UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null)
					{
						if (PartCondition.Instance == null)
						{
							goto IL_00b0;
						}
						if (PartCondition.Instance.IsInPain((string)o))
						{
							goto IL_00aa;
						}
					}
					MassageActionInfo massageActionInfo = MildestUnlocked(pose, (string)o);
					bool flag = massageActionInfo == null;
					return !flag;
				}
				goto IL_00aa;
			}
			goto IL_00b0;
			IL_00aa:
			return false;
			IL_00b0:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass165_0
	{
		public Entry entry;

		internal bool _003CHandleSelectionChanged_003Eb__0(string p)
		{
			Entry entry = this.entry;
			if (this.entry != null)
			{
				return p == entry.part;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	[CompilerGenerated]
	private sealed class _003CCutRoutine_003Ed__135 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		public RageReaction rage;

		private int _003Cchoice_003E5__2;

		object IEnumerator<object>.Current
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
		public _003CCutRoutine_003Ed__135(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 != 1)
						{
							goto IL_0564;
						}
						RageReaction rageReaction = rage;
						_003C_003E1__state = -1;
						if (!rageReaction._003CIsPlaying_003Ek__BackingField)
						{
							rageReaction.ClearLines();
						}
					}
					else
					{
						_003C_003E1__state = -1;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v121 @ rax_v39+20]");
						bool flag2 = 0f < arinRequest.hushHighArousal;
						bool flag3 = !flag2;
						bool flag4 = _003Cchoice_003E5__2 != 1;
						bool flag5 = flag3;
						if (!flag4)
						{
							flag5 = true;
						}
						if (flag5)
						{
							arinRequest.hushed = true;
							arinRequest.Cancel();
							if (_003Cchoice_003E5__2 == 1 && !arinRequest.hushMGiven)
							{
								arinRequest.hushMGiven = true;
								DataManager instance = DataManager.instance;
								instance.nowPlayer.AddM(arinRequest.hushMGain);
								bool flag6 = (UnityEngine.Object)(object)arinRequest.uiManager != (UnityEngine.Object)null;
								bool flag7 = !flag6;
								object obj3 = 0;
								if (!flag7)
								{
									arinRequest.uiManager.UpdateSM();
									obj3 = 0;
								}
							}
						}
						RageReaction rageReaction2 = rage;
						if (!rageReaction2._003CIsPlaying_003Ek__BackingField)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object arg = "high";
							if (!flag3)
							{
								arg = "low";
							}
							object arg2 = default;
							string prefix = $"request_cut_{arg2}_{arg}";
							string key = RandomKey(prefix);
							IEnumerator enumerator = arinRequest.SayParts(arg: (!flag5) ? arinRequest.RequestList() : null, rage: rage, key: key);
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 3;
							goto IL_05e3;
						}
					}
					arinRequest._003CIsSaying_003Ek__BackingField = false;
					goto IL_0564;
				}
				_003C_003E1__state = -1;
				if (arinRequest != null)
				{
					arinRequest.PauseForChoice(pause: false);
					RageReaction rageReaction3 = rage;
					if (rage != null)
					{
						int num = rageReaction3._003CLastChoiceIndex_003Ek__BackingField + 1;
						_003Cchoice_003E5__2 = num;
						if (rage != null)
						{
							rage.ClearLines();
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object arg3 = default;
							string prefix2 = $"request_cut_player_{arg3}";
							string line = RandomLine(prefix2);
							if (rage != null)
							{
								rage.ShowPlayerText(line);
								if (rage != null)
								{
									IEnumerator enumerator2 = rage.WaitLine();
									_003C_003E2__current = enumerator2;
									_003C_003E1__state = 2;
									goto IL_05e3;
								}
							}
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			_003C_003E1__state = -1;
			arinRequest.talkedThisTurn = true;
			arinRequest._003CIsSaying_003Ek__BackingField = true;
			rage.CutArinLine();
			arinRequest.PauseForChoice(pause: true);
			List<string> list = new List<string>();
			string text = LanguageManager.GetText("talk_cut_choice_1");
			list.Add(text);
			string text2 = LanguageManager.GetText("talk_cut_choice_2");
			list.Add(text2);
			string text3 = LanguageManager.GetText("talk_cut_choice_3");
			list.Add(text3);
			string text4 = LanguageManager.GetText("talk_cut_prompt");
			IEnumerator enumerator3 = rage.AskChoicesText(list, text4);
			_003C_003E2__current = enumerator3;
			_003C_003E1__state = 1;
			goto IL_05e3;
			IL_05e3:
			return true;
			IL_0564:
			return false;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CDozeChoice_003Ed__129 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		private RageReaction _003Crage_003E5__2;

		object IEnumerator<object>.Current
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
		public _003CDozeChoice_003Ed__129(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_048c;
					}
					_003C_003E1__state = -1;
					if (IsDozing)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
						object obj2 = default;
						object obj3 = default;
						if (obj2 == null || _003C_003E4__this == null || obj3 == null)
						{
							goto IL_0455;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rax_v46+1C]");
						object obj4 = 0 - arinRequest.dozeAskRelaxationLoss;
						bool flag2 = 0 >= (nint)obj4;
						object obj5 = 0;
						if (!flag2)
						{
							obj5 = obj4;
						}
					}
					if (MassageGaugeUI.Instance != null)
					{
						MassageGaugeUI.Instance.RefreshAll();
					}
					BodyPose?.RefreshComfortIdle();
					if (_003C_003E4__this != null)
					{
						arinRequest.nextOrderKind = "doze";
						goto IL_024c;
					}
				}
				else
				{
					RageReaction rageReaction = _003Crage_003E5__2;
					_003C_003E1__state = -1;
					if (_003Crage_003E5__2 != null)
					{
						if (rageReaction._003CLastChoiceIndex_003Ek__BackingField != 0)
						{
							if (_003C_003E4__this != null)
							{
								arinRequest.hushed = true;
								_003C_003E4__this.ResetOrderLine();
								goto IL_024c;
							}
						}
						else
						{
							string line = RandomLine("request_doze_ask_player");
							if (_003Crage_003E5__2 != null)
							{
								_003Crage_003E5__2.ShowPlayerText(line);
								if (_003Crage_003E5__2 != null)
								{
									IEnumerator enumerator = _003Crage_003E5__2.WaitLine();
									_003C_003E2__current = enumerator;
									_003C_003E1__state = 2;
									return true;
								}
							}
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				_003Crage_003E5__2 = RageReaction.Instance;
				if (!((UnityEngine.Object)(object)_003Crage_003E5__2 != (UnityEngine.Object)null))
				{
					goto IL_048c;
				}
				RageReaction rageReaction2 = _003Crage_003E5__2;
				if (_003Crage_003E5__2 != null)
				{
					if (rageReaction2._003CIsPlaying_003Ek__BackingField)
					{
						goto IL_048c;
					}
					if (_003C_003E4__this != null)
					{
						arinRequest._003CIsSaying_003Ek__BackingField = true;
						List<string> list = new List<string>();
						string text = LanguageManager.GetText("talk_choice_doze_ask");
						if (list != null)
						{
							list.Add(text);
							string text2 = LanguageManager.GetText("talk_choice_doze_ownway");
							list.Add(text2);
							if (_003Crage_003E5__2 != null)
							{
								IEnumerator enumerator2 = _003Crage_003E5__2.AskChoicesText(list);
								_003C_003E2__current = enumerator2;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
				}
			}
			goto IL_0455;
			IL_048c:
			return false;
			IL_024c:
			arinRequest._003CIsSaying_003Ek__BackingField = false;
			goto IL_048c;
			IL_0455:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CFadeMemoRoutine_003Ed__172 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		public float target;

		private float _003Cstart_003E5__2;

		private float _003Ct_003E5__3;

		object IEnumerator<object>.Current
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
		public _003CFadeMemoRoutine_003Ed__172(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			float num;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null && arinRequest.memoGroup != null)
				{
					float alpha = arinRequest.memoGroup.alpha;
					_003Cstart_003E5__2 = alpha;
					_003Ct_003E5__3 = 0f;
					num = _003Ct_003E5__3;
					goto IL_0126;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0259;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3);
				if (_003C_003E4__this != null)
				{
					goto IL_0126;
				}
			}
			goto IL_025f;
			IL_0259:
			return false;
			IL_025f:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0126:
			if (0.25f > num)
			{
				float num2 = _003Ct_003E5__3 * 4f;
				if (!(0f > num2))
				{
					if (num2 > 1f)
					{
						num2 = 1f;
					}
				}
				else
				{
					num2 = 0f;
				}
				if (arinRequest.memoGroup != null)
				{
					float num3 = target - _003Cstart_003E5__2;
					float num4 = num3 * num2;
					float alpha2 = num4 + _003Cstart_003E5__2;
					arinRequest.memoGroup.alpha = alpha2;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if (arinRequest.memoGroup != null)
			{
				arinRequest.memoGroup.alpha = target;
				arinRequest.dimRoutine = null;
				goto IL_0259;
			}
			goto IL_025f;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CGreetingRoutine_003Ed__95 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public string key;

		public ArinRequest _003C_003E4__this;

		private bool _003CusedFace_003E5__2;

		private int _003Cpart_003E5__3;

		private string _003CpartKey_003E5__4;

		object IEnumerator<object>.Current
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
		public _003CGreetingRoutine_003Ed__95(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						object obj3 = obj2 - 1;
						if (!flag)
						{
							if ((nint)obj3 != 1)
							{
								goto IL_0345;
							}
							_003C_003E1__state = -1;
							_003CpartKey_003E5__4 = null;
							int num = _003Cpart_003E5__3 + 1;
							_003Cpart_003E5__3 = num;
							goto IL_04e6;
						}
						_003C_003E1__state = -1;
						goto IL_0375;
					}
					_003C_003E1__state = -1;
					if (_003C_003E4__this == null)
					{
						goto IL_04af;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if (_003C_003E4__this == null)
					{
						goto IL_04af;
					}
					arinRequest._003CIsSaying_003Ek__BackingField = false;
				}
				bool flag2 = _003C_003E4__this.CanIssue(waitTip: false);
				object obj4 = 0;
				if (!flag2)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					goto IL_0586;
				}
			}
			else
			{
				_003C_003E1__state = -1;
				string text = GreetingFace(key);
				bool flag3 = text == null;
				bool flag4 = !flag3;
				_003CusedFace_003E5__2 = flag4;
				Object val = (UnityEngine.Object)(object)RageReaction.Instance;
				string text2 = key + "_player";
				bool flag5 = HasText(text2);
				bool flag6 = !flag5;
				object obj4 = 0;
				if (!flag6)
				{
					bool flag7 = (UnityEngine.Object)(object)RageReaction.Instance != (UnityEngine.Object)null;
					bool flag8 = !flag7;
					obj4 = 0;
					if (!flag8)
					{
						if (RageReaction.Instance != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v106 @ rsi_v15 (UnityEngine.Object)+20]");
							bool flag9 = (nint)0 != 0;
							obj4 = 0;
							if (flag9)
							{
								goto IL_02ae;
							}
							if (_003C_003E4__this != null)
							{
								arinRequest._003CIsSaying_003Ek__BackingField = true;
								string text3 = key + "_player";
								string text4 = LanguageManager.GetText(text3);
								RageReaction.Instance.ShowPlayerText(text4);
								IEnumerator enumerator = RageReaction.Instance.WaitLine();
								_003C_003E2__current = enumerator;
								_003C_003E1__state = 1;
								goto IL_0586;
							}
						}
						goto IL_04af;
					}
				}
			}
			goto IL_02ae;
			IL_02ae:
			_003Cpart_003E5__3 = 1;
			goto IL_04e6;
			IL_04af:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_03cd:
			string text5 = GreetingFace(_003CpartKey_003E5__4);
			if (text5 != null)
			{
				_003CusedFace_003E5__2 = true;
				BodyPoseController bodyPose = BodyPose;
				if (bodyPose != null)
				{
					float num2 = bodyPose.HoldFace(text5, once: true);
				}
			}
			string text6 = LanguageManager.GetText(_003CpartKey_003E5__4);
			if (_003C_003E4__this == null)
			{
				goto IL_04af;
			}
			IEnumerator enumerator2 = _003C_003E4__this.Say(text6);
			_003C_003E2__current = enumerator2;
			_003C_003E1__state = 4;
			goto IL_0586;
			IL_0345:
			return false;
			IL_0375:
			if (_003C_003E4__this == null)
			{
				goto IL_04af;
			}
			if (_003C_003E4__this.CanIssue(waitTip: false))
			{
				goto IL_03cd;
			}
			_003C_003E2__current = null;
			_003C_003E1__state = 3;
			goto IL_0586;
			IL_0586:
			return true;
			IL_04e6:
			bool flag10 = _003Cpart_003E5__3 == 1;
			object obj5 = key;
			if (!flag10)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string text7 = $"{key}_{arg}";
				obj5 = text7;
			}
			_003CpartKey_003E5__4 = (string)obj5;
			if (!HasText(_003CpartKey_003E5__4))
			{
				if (_003CusedFace_003E5__2)
				{
					BodyPose?.ReleaseFace();
				}
				goto IL_0345;
			}
			if (_003Cpart_003E5__3 > 1)
			{
				goto IL_0375;
			}
			goto IL_03cd;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CHush_003Ed__139 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		public RageReaction rage;

		object IEnumerator<object>.Current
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
		public _003CHush_003Ed__139(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_031b;
					}
					RageReaction rageReaction = rage;
					_003C_003E1__state = -1;
					if (rage != null)
					{
						if (!rageReaction._003CIsPlaying_003Ek__BackingField)
						{
							rage.ClearLines();
						}
						goto IL_010a;
					}
				}
				else
				{
					RageReaction rageReaction2 = rage;
					_003C_003E1__state = -1;
					if (rage != null)
					{
						if (rageReaction2._003CIsPlaying_003Ek__BackingField)
						{
							goto IL_010a;
						}
						string key = RandomKey("request_ownway_reply");
						if (_003C_003E4__this != null)
						{
							IEnumerator enumerator = _003C_003E4__this.SayParts(rage, key);
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 2;
							return true;
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
				{
					string value = _003C_003E4__this.RequestList();
					arinRequest.talkedThisTurn = true;
					arinRequest.hushed = true;
					arinRequest._003CIsSaying_003Ek__BackingField = true;
					if (rage != null)
					{
						rage.ClearLines();
						_003C_003E4__this.Cancel();
						string template = RandomLine("request_ownway_player");
						string line = LineFormat.Format(template, value);
						if (rage != null)
						{
							rage.ShowPlayerText(line);
							if (rage != null)
							{
								IEnumerator enumerator2 = rage.WaitLine();
								_003C_003E2__current = enumerator2;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
				}
			}
			goto IL_02e4;
			IL_031b:
			return false;
			IL_010a:
			if (_003C_003E4__this == null)
			{
				goto IL_02e4;
			}
			arinRequest._003CIsSaying_003Ek__BackingField = false;
			goto IL_031b;
			IL_02e4:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CIssueRoutine_003Ed__122 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		public float delay;

		private UIManager _003Cui_003E5__2;

		private string _003CposeKey_003E5__3;

		private string _003CorderKey_003E5__4;

		private int _003Cpart_003E5__5;

		object IEnumerator<object>.Current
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
		public _003CIssueRoutine_003Ed__122(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			int num = _003C_003E1__state;
			if (_003C_003E1__state <= 10)
			{
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v52 @ rdx_v1+562A60+v31 @ rax_v2 (System.Int32)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)");
			}
			return false;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CMemoInAfterTip_003Ed__173 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		object IEnumerator<object>.Current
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
		public _003CMemoInAfterTip_003Ed__173(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			bool isShowing;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj == 1)
					{
						_003C_003E1__state = -1;
					}
					goto IL_01c9;
				}
				_003C_003E1__state = -1;
				isShowing = TipToast.IsShowing;
				if (_003C_003E4__this != null)
				{
					goto IL_0109;
				}
			}
			else
			{
				_003C_003E1__state = -1;
				bool isShowing2 = TipToast.IsShowing;
				if (_003C_003E4__this != null)
				{
					arinRequest.hiddenForTip = isShowing2;
					isShowing = TipToast.IsShowing;
					goto IL_0109;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0109:
			if (isShowing)
			{
				if (arinRequest.active)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if (arinRequest.active)
			{
				arinRequest.hiddenForTip = false;
				IEnumerator enumerator = _003C_003E4__this.MemoInRoutine();
				_003C_003E2__current = enumerator;
				_003C_003E1__state = 2;
				return true;
			}
			goto IL_01c9;
			IL_01c9:
			return false;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CMemoInRoutine_003Ed__174 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		private float _003Ct_003E5__2;

		object IEnumerator<object>.Current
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
		public _003CMemoInRoutine_003Ed__174(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			float num;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
				{
					if (!((UnityEngine.Object)(object)arinRequest.memo != (UnityEngine.Object)null))
					{
						goto IL_028a;
					}
					if (arinRequest.memo != null)
					{
						GameObject gameObject = ((Component)arinRequest.memo).gameObject;
						if (gameObject != null)
						{
							gameObject.SetActive(true);
							if (arinRequest.memo != null)
							{
								object obj = default;
								((Transform)arinRequest.memo).localScale = obj;
								_003Ct_003E5__2 = 0f;
								num = _003Ct_003E5__2;
								goto IL_015d;
							}
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_028a;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				num = (_003Ct_003E5__2 = deltaTime + _003Ct_003E5__2);
				if (_003C_003E4__this != null)
				{
					goto IL_015d;
				}
			}
			goto IL_0298;
			IL_015d:
			Vector2 anchoredPosition = default;
			if (0.25f > num)
			{
				if (arinRequest.memoGroup != null)
				{
					float alpha = _003Ct_003E5__2 * 4f;
					arinRequest.memoGroup.alpha = alpha;
					if (arinRequest.memo != null)
					{
						arinRequest.memo.anchoredPosition = anchoredPosition;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if (arinRequest.memoGroup != null)
			{
				arinRequest.memoGroup.alpha = 1f;
				if (arinRequest.memo != null)
				{
					arinRequest.memo.anchoredPosition = anchoredPosition;
					goto IL_028a;
				}
			}
			goto IL_0298;
			IL_0298:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_028a:
			return false;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CMemoOutRoutine_003Ed__176 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		public bool obeyed;

		private float _003Cstart_003E5__2;

		private float _003Ct_003E5__3;

		object IEnumerator<object>.Current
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
		public _003CMemoOutRoutine_003Ed__176(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			MonoBehaviour val = (MonoBehaviour)(object)_003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			float num;
			float num2;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (flag)
					{
						_003C_003E1__state = -1;
						goto IL_0217;
					}
					if ((nint)obj2 != 1)
					{
						goto IL_049f;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3);
					if (_003C_003E4__this != null)
					{
						goto IL_0581;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					float deltaTime2 = Time.deltaTime;
					num2 = (_003Ct_003E5__3 = deltaTime2 + _003Ct_003E5__3);
					if (_003C_003E4__this != null)
					{
						goto IL_05a1;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
					if (!((UnityEngine.Object)(object)0 != (UnityEngine.Object)null))
					{
						goto IL_049f;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
					if ((nint)0 != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
						GameObject gameObject = ((Component)0).gameObject;
						if (gameObject != null)
						{
							if (!gameObject.activeSelf)
							{
								goto IL_049f;
							}
							if (!obeyed)
							{
								goto IL_0217;
							}
							_003Ct_003E5__3 = 0f;
							num2 = _003Ct_003E5__3;
							goto IL_05a1;
						}
					}
				}
			}
			goto IL_054a;
			IL_054a:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_049f:
			return false;
			IL_05a1:
			Vector3 val2 = default;
			if (!(0.2f > num2))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
				if ((nint)0 == 0)
				{
					goto IL_054a;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
				((Transform)0).localScale = val2;
				WaitForSeconds val3 = new WaitForSeconds(0.5f);
				_003C_003E2__current = val3;
				_003C_003E1__state = 2;
			}
			else
			{
				nint num3 = (nint)typeof(Vector3);
				float num4 = _003Ct_003E5__3 / 0.2f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v598 @ rax_v16 (Il2CppClass<UnityEngine.Vector3>)+B8]");
				nint num5 = 0;
				float num6 = num4 * (float)Math.PI;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
				if ((nint)0 == 0)
				{
					goto IL_054a;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
				((Transform)0).localScale = val2;
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
			}
			goto IL_065b;
			IL_065b:
			return true;
			IL_0217:
			if (_003C_003E4__this != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+E8]");
				if ((nint)0 != 0)
				{
					ArinRequest arinRequest = _003C_003E4__this;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+E8]");
					((MonoBehaviour)arinRequest).StopCoroutine((Coroutine)(object)0);
					_ = 0;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+178]");
				if ((nint)0 != 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+178]");
					float alpha = ((CanvasGroup)0).alpha;
					_003Cstart_003E5__2 = alpha;
					_003Ct_003E5__3 = 0f;
					num = _003Ct_003E5__3;
					goto IL_0581;
				}
			}
			goto IL_054a;
			IL_0581:
			if (0.35f > num)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+D8]");
				if ((nint)0 != 0)
				{
					goto IL_049f;
				}
				float num7 = _003Ct_003E5__3 / 0.35f;
				if (!(0f > num7))
				{
					if (num7 > 1f)
					{
						num7 = 1f;
					}
				}
				else
				{
					num7 = 0f;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+178]");
				if ((nint)0 != 0)
				{
					float num8 = 0f - _003Cstart_003E5__2;
					float num9 = num8 * num7;
					float alpha2 = num9 + _003Cstart_003E5__2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+178]");
					((CanvasGroup)0).alpha = alpha2;
					_003C_003E2__current = null;
					_003C_003E1__state = 3;
					goto IL_065b;
				}
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+D8]");
				if ((nint)0 != 0)
				{
					goto IL_049f;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+178]");
				if ((nint)0 != 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+178]");
					((CanvasGroup)0).alpha = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
					if ((nint)0 != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v35 @ rbx_v1 (UnityEngine.MonoBehaviour)+170]");
						GameObject gameObject2 = ((Component)0).gameObject;
						if (gameObject2 != null)
						{
							gameObject2.SetActive(false);
							goto IL_049f;
						}
					}
				}
			}
			goto IL_054a;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CMemoResultRoutine_003Ed__175 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		public bool obeyed;

		object IEnumerator<object>.Current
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
		public _003CMemoResultRoutine_003Ed__175(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (flag)
				{
					_003C_003E1__state = -1;
					return false;
				}
				object obj2 = obj - 1;
				if (!flag)
				{
					object obj3 = obj2 - 1;
					if (!flag)
					{
						if ((nint)obj3 != 1)
						{
							goto IL_03c5;
						}
						_003C_003E1__state = -1;
					}
					else
					{
						_003C_003E1__state = -1;
						if (_003C_003E4__this == null)
						{
							goto IL_038e;
						}
						if (!arinRequest.active)
						{
							IEnumerator enumerator = _003C_003E4__this.MemoOutRoutine(obeyed);
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 4;
							return true;
						}
					}
					if (_003C_003E4__this != null)
					{
						goto IL_00fe;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if (_003C_003E4__this != null)
					{
						goto IL_02f1;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
				{
					if (!((UnityEngine.Object)(object)arinRequest.memo != (UnityEngine.Object)null))
					{
						goto IL_00fe;
					}
					if (arinRequest.memo != null)
					{
						GameObject gameObject = ((Component)arinRequest.memo).gameObject;
						if (gameObject != null)
						{
							if (!gameObject.activeSelf)
							{
								goto IL_00fe;
							}
							if (obeyed)
							{
								if (arinRequest.dimRoutine != null)
								{
									((MonoBehaviour)_003C_003E4__this).StopCoroutine(arinRequest.dimRoutine);
								}
								IEnumerator enumerator2 = _003C_003E4__this.FadeMemoRoutine(1f);
								Coroutine dimRoutine = ((MonoBehaviour)_003C_003E4__this).StartCoroutine(enumerator2);
								arinRequest.dimRoutine = dimRoutine;
								goto IL_02f1;
							}
							IEnumerator enumerator3 = _003C_003E4__this.MemoOutRoutine(obeyed: false);
							_003C_003E2__current = enumerator3;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
			}
			goto IL_038e;
			IL_03c5:
			return false;
			IL_00fe:
			arinRequest._003CIsShowingResult_003Ek__BackingField = false;
			goto IL_03c5;
			IL_038e:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_02f1:
			if (arinRequest.dimRoutine != null)
			{
				_003C_003E2__current = null;
				_003C_003E1__state = 2;
				return true;
			}
			WaitForSeconds val = new WaitForSeconds(0.35f);
			_003C_003E2__current = val;
			_003C_003E1__state = 3;
			return true;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CNagBeforeCombo_003Ed__103 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		object IEnumerator<object>.Current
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
		public _003CNagBeforeCombo_003Ed__103(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A710C]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			ArinRequest arinRequest = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				if ((arinRequest.active ? 1 : 0) != _003C_003E1__state && (arinRequest.inCombo ? 1 : 0) != _003C_003E1__state && (arinRequest.poseOrder ? 1 : 0) != _003C_003E1__state)
				{
					bool flag = (arinRequest.poseOrderNagged ? 1 : 0) == _003C_003E1__state;
					string prefix = "request_pose_nag_first";
					if (!flag)
					{
						prefix = "request_pose_nag_again";
					}
					arinRequest.poseOrderNagged = true;
					string line = RouteLine(prefix);
					IEnumerator enumerator = _003C_003E4__this.Say(line);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			return false;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CPoseResumeRoutine_003Ed__143 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		private RageReaction _003Crage_003E5__2;

		object IEnumerator<object>.Current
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
		public _003CPoseResumeRoutine_003Ed__143(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_013c;
					}
					RageReaction rageReaction = _003Crage_003E5__2;
					_003C_003E1__state = -1;
					if (_003Crage_003E5__2 != null)
					{
						if (!rageReaction._003CIsPlaying_003Ek__BackingField)
						{
							_003Crage_003E5__2.ClearLines();
						}
						goto IL_010a;
					}
				}
				else
				{
					RageReaction rageReaction2 = _003Crage_003E5__2;
					_003C_003E1__state = -1;
					if (_003Crage_003E5__2 != null)
					{
						if (rageReaction2._003CIsPlaying_003Ek__BackingField)
						{
							goto IL_010a;
						}
						string line = RandomLine("request_resume_pose");
						if (_003Crage_003E5__2 != null)
						{
							_003Crage_003E5__2.ShowArinText(line);
							if (_003Crage_003E5__2 != null)
							{
								IEnumerator enumerator = _003Crage_003E5__2.WaitLine();
								_003C_003E2__current = enumerator;
								_003C_003E1__state = 2;
								return true;
							}
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
				{
					arinRequest.talkedThisTurn = true;
					_003Crage_003E5__2 = RageReaction.Instance;
					if (!((UnityEngine.Object)(object)_003Crage_003E5__2 != (UnityEngine.Object)null))
					{
						goto IL_0363;
					}
					RageReaction rageReaction3 = _003Crage_003E5__2;
					if (_003Crage_003E5__2 != null)
					{
						if (rageReaction3._003CIsPlaying_003Ek__BackingField)
						{
							goto IL_0363;
						}
						arinRequest._003CIsSaying_003Ek__BackingField = true;
						string line2 = RandomLine("request_resume_player");
						if (_003Crage_003E5__2 != null)
						{
							_003Crage_003E5__2.ShowPlayerText(line2);
							if (_003Crage_003E5__2 != null)
							{
								IEnumerator enumerator2 = _003Crage_003E5__2.WaitLine();
								_003C_003E2__current = enumerator2;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
				}
			}
			goto IL_031c;
			IL_0363:
			arinRequest.flowRoutine = null;
			goto IL_013c;
			IL_013c:
			return false;
			IL_010a:
			if (_003C_003E4__this == null)
			{
				goto IL_031c;
			}
			arinRequest._003CIsSaying_003Ek__BackingField = false;
			goto IL_0363;
			IL_031c:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CResumeRoutine_003Ed__144 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		object IEnumerator<object>.Current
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
		public _003CResumeRoutine_003Ed__144(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			bool result;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					bool flag2 = (nint)obj != 1;
					result = false;
					if (!flag2)
					{
						_003C_003E1__state = -1;
						return false;
					}
					goto IL_0221;
				}
				_003C_003E1__state = -1;
				if (_003C_003E4__this == null)
				{
					goto IL_01ea;
				}
				arinRequest._003CIsSaying_003Ek__BackingField = false;
			}
			else
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this == null)
				{
					goto IL_01ea;
				}
				arinRequest.talkedThisTurn = true;
				bool flag3 = (byte)(~(arinRequest.hushedAuto ? 1u : 0u)) != 0;
				arinRequest.hushed = false;
				string nextOrderKind = "ownway";
				if (!flag3)
				{
					nextOrderKind = "resume_auto";
				}
				arinRequest.nextOrderKind = nextOrderKind;
				Object val = (UnityEngine.Object)(object)RageReaction.Instance;
				if ((UnityEngine.Object)(object)RageReaction.Instance != (UnityEngine.Object)null)
				{
					if (RageReaction.Instance == null)
					{
						goto IL_01ea;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rsi_v5 (UnityEngine.Object)+20]");
					if ((nint)0 == 0)
					{
						arinRequest._003CIsSaying_003Ek__BackingField = true;
						string line = RandomLine("request_resume_player");
						RageReaction.Instance.ShowPlayerText(line);
						IEnumerator enumerator = RageReaction.Instance.WaitLine();
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			IEnumerator enumerator2 = _003C_003E4__this.IssueRoutine(arinRequest.nextDelay);
			_003C_003E2__current = enumerator2;
			_003C_003E1__state = 2;
			result = true;
			goto IL_0221;
			IL_0221:
			return result;
			IL_01ea:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CSay_003Ed__133 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public string line;

		public ArinRequest _003C_003E4__this;

		private RageReaction _003Crage_003E5__2;

		object IEnumerator<object>.Current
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
		public _003CSay_003Ed__133(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Crage_003E5__2 = RageReaction.Instance;
				if ((UnityEngine.Object)(object)_003Crage_003E5__2 != (UnityEngine.Object)null)
				{
					RageReaction rageReaction = _003Crage_003E5__2;
					if (_003Crage_003E5__2 != null)
					{
						if (rageReaction._003CIsPlaying_003Ek__BackingField || string.IsNullOrEmpty(line))
						{
							goto IL_0258;
						}
						if (_003C_003E4__this != null)
						{
							arinRequest._003CIsSaying_003Ek__BackingField = true;
							if (_003Crage_003E5__2 != null)
							{
								_003Crage_003E5__2.ShowArinText(line);
								if (_003Crage_003E5__2 != null)
								{
									IEnumerator enumerator = _003Crage_003E5__2.WaitLine();
									_003C_003E2__current = enumerator;
									_003C_003E1__state = 1;
									return true;
								}
							}
						}
					}
					goto IL_020e;
				}
			}
			else if (_003C_003E1__state == 1)
			{
				RageReaction rageReaction2 = _003Crage_003E5__2;
				_003C_003E1__state = -1;
				if (_003Crage_003E5__2 != null)
				{
					if (!rageReaction2._003CIsPlaying_003Ek__BackingField)
					{
						_003Crage_003E5__2.ClearLines();
					}
					if (_003C_003E4__this != null)
					{
						arinRequest._003CIsSaying_003Ek__BackingField = false;
						goto IL_0258;
					}
				}
				goto IL_020e;
			}
			goto IL_0258;
			IL_020e:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0258:
			return false;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CSayOrder_003Ed__134 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public string line;

		public ArinRequest _003C_003E4__this;

		public string face;

		private RageReaction _003Crage_003E5__2;

		private float _003Cend_003E5__3;

		object IEnumerator<object>.Current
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
		public _003CSayOrder_003Ed__134(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			float time;
			float num;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_070d;
					}
					_003C_003E1__state = -1;
					if (_003C_003E4__this != null)
					{
						goto IL_0686;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					time = Time.time;
					num = _003Cend_003E5__3;
					if (_003C_003E4__this != null)
					{
						goto IL_071b;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				_003Crage_003E5__2 = RageReaction.Instance;
				if (!((UnityEngine.Object)(object)_003Crage_003E5__2 != (UnityEngine.Object)null))
				{
					goto IL_070d;
				}
				RageReaction rageReaction = _003Crage_003E5__2;
				if (_003Crage_003E5__2 != null)
				{
					if (rageReaction._003CIsPlaying_003Ek__BackingField || string.IsNullOrEmpty(line))
					{
						goto IL_070d;
					}
					if (_003C_003E4__this != null)
					{
						arinRequest._003CIsSaying_003Ek__BackingField = true;
						if (face != null)
						{
							BodyPoseController bodyPose = BodyPose;
							if (bodyPose != null)
							{
								float num2 = bodyPose.HoldFace(face, once: true);
								bool flag2 = false;
							}
						}
						if (_003Crage_003E5__2 != null)
						{
							_003Crage_003E5__2.ShowArinText(line);
							arinRequest.hushClicked = false;
							DataManager instance = DataManager.instance;
							if (DataManager.instance != null)
							{
								PlayerData nowPlayer = instance.nowPlayer;
								if (instance.nowPlayer != null)
								{
									bool flag3 = nowPlayer.smChoice != 0;
									Action action = null;
									if (!flag3)
									{
										bool isGuiding = MassageTutorial.IsGuiding;
										action = null;
										if (!isGuiding)
										{
											if (_003Crage_003E5__2 == null)
											{
												goto IL_06d6;
											}
											bool isPlayerLineShown = _003Crage_003E5__2.IsPlayerLineShown;
											action = null;
											if (!isPlayerLineShown)
											{
												Action action2 = () =>
												{
													_003C_003E4__this.hushClicked = true;
												};
												_003C_003E4__this.ShowTalkButton("talk_cut_button", action2);
												bool flag2 = false;
												action = action2;
											}
										}
									}
									float time2 = Time.time;
									if (_003Crage_003E5__2 != null)
									{
										float lastLineDuration = _003Crage_003E5__2.LastLineDuration;
										float num3 = lastLineDuration + time2;
										_003Cend_003E5__3 = num3;
										time = Time.time;
										num = _003Cend_003E5__3;
										goto IL_071b;
									}
								}
							}
						}
					}
				}
			}
			goto IL_06d6;
			IL_06d6:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0686:
			arinRequest._003CIsSaying_003Ek__BackingField = false;
			goto IL_070d;
			IL_070d:
			return false;
			IL_071b:
			if (num > time && !arinRequest.hushClicked)
			{
				RageReaction rageReaction2 = _003Crage_003E5__2;
				if (_003Crage_003E5__2 == null)
				{
					goto IL_06d6;
				}
				if (!rageReaction2._003CIsPlaying_003Ek__BackingField)
				{
					if (arinRequest.talkShown)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502650");
						Object val = default;
						if (val != (UnityEngine.Object)null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502650");
							object obj2 = default;
							if (obj2 == null)
							{
								goto IL_06d6;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v254 @ rax_v32+20]");
							if ((nint)0 != 0)
							{
								_003C_003E4__this.HideTalkButton();
							}
						}
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			_003C_003E4__this.HideTalkButton();
			bool flag4 = (UnityEngine.Object)(object)ActionOrderManager.Instance != (UnityEngine.Object)null;
			bool flag5 = !flag4;
			object obj3 = null;
			if (!flag5)
			{
				ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
				if (ActionOrderManager.Instance == null)
				{
					goto IL_06d6;
				}
				obj3 = actionOrderManager._003CIsConfirming_003Ek__BackingField;
			}
			if (face != null && !arinRequest.hushClicked)
			{
				RageReaction rageReaction3 = _003Crage_003E5__2;
				if (_003Crage_003E5__2 == null)
				{
					goto IL_06d6;
				}
				if (!rageReaction3._003CIsPlaying_003Ek__BackingField && obj3 == null)
				{
					BodyPose?.ReleaseFace();
				}
			}
			RageReaction rageReaction4 = _003Crage_003E5__2;
			if (!arinRequest.hushClicked)
			{
				if (_003Crage_003E5__2 != null)
				{
					if (!rageReaction4._003CIsPlaying_003Ek__BackingField)
					{
						_003Crage_003E5__2.ClearLines();
					}
					goto IL_0686;
				}
				goto IL_06d6;
			}
			IEnumerator enumerator = _003C_003E4__this.CutRoutine(_003Crage_003E5__2);
			_003C_003E2__current = enumerator;
			_003C_003E1__state = 2;
			return true;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CSayParts_003Ed__136 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public string key;

		public RageReaction rage;

		public string arg;

		private int _003Cpart_003E5__2;

		object IEnumerator<object>.Current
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
		public _003CSayParts_003Ed__136(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			if (_003C_003E1__state == 0)
			{
				_003Cpart_003E5__2 = 1;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_01bc;
				}
				int num = _003Cpart_003E5__2 + 1;
				_003Cpart_003E5__2 = num;
			}
			bool flag = key == null;
			_003C_003E1__state = -1;
			if (!flag)
			{
				RageReaction rageReaction = rage;
				if (rage == null)
				{
					goto IL_01c2;
				}
				if (!rageReaction._003CIsPlaying_003Ek__BackingField)
				{
					bool flag2 = _003Cpart_003E5__2 == 1;
					object obj = key;
					if (!flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg = default;
						string text = $"{key}_{arg}";
						obj = text;
					}
					if (HasText((string)obj))
					{
						string text2 = LanguageManager.GetText((string)obj);
						bool flag3 = this.arg == null;
						string line = text2;
						if (!flag3)
						{
							string text3 = LineFormat.Format(text2, this.arg);
							line = text3;
						}
						if (rage != null)
						{
							rage.ShowArinText(line);
							if (rage != null)
							{
								IEnumerator enumerator = rage.WaitLine();
								_003C_003E2__current = enumerator;
								_003C_003E1__state = 1;
								return true;
							}
						}
						goto IL_01c2;
					}
				}
			}
			goto IL_01bc;
			IL_01bc:
			return false;
			IL_01c2:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CSayThenIssue_003Ed__118 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		public string line;

		public float delay;

		object IEnumerator<object>.Current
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
		public _003CSayThenIssue_003Ed__118(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				bool result;
				if (!flag)
				{
					bool flag2 = (nint)obj != 1;
					result = false;
					if (!flag2)
					{
						_003C_003E1__state = -1;
						return false;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if (_003C_003E4__this == null)
					{
						goto IL_0149;
					}
					IEnumerator enumerator = _003C_003E4__this.IssueRoutine(delay);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 2;
					result = true;
				}
				return result;
			}
			_003C_003E1__state = -1;
			if (_003C_003E4__this != null)
			{
				IEnumerator enumerator2 = _003C_003E4__this.Say(line);
				_003C_003E2__current = enumerator2;
				_003C_003E1__state = 1;
				return true;
			}
			goto IL_0149;
			IL_0149:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CStartFace_003Ed__93 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public string greetingKey;

		public bool uncomfortable;

		object IEnumerator<object>.Current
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
		public _003CStartFace_003Ed__93(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				string text = GreetingFace(greetingKey);
				if (uncomfortable)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
					object obj = default;
					if (obj == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					_ = 1;
					BodyPose?.RefreshComfortIdle();
				}
				if (text != null && !MassageTutorial.IsGuiding)
				{
					BodyPoseController bodyPose = BodyPose;
					if (bodyPose != null)
					{
						float num = bodyPose.HoldFace(text, once: true, frozen: true);
					}
				}
			}
			return false;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private sealed class _003CTalkRoutine_003Ed__142 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinRequest _003C_003E4__this;

		private List<(string key, Func<IEnumerator> run)> _003Coptions_003E5__2;

		private RageReaction _003Crage_003E5__3;

		object IEnumerator<object>.Current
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
		public _003CTalkRoutine_003Ed__142(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			List<string> list = (List<string>)_003C_003E1__state;
			ArinRequest arinRequest = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				list = (List<string>)(list - 1);
				if (!flag)
				{
					if ((nint)list != 1)
					{
						goto IL_0064;
					}
					_003C_003E1__state = -1;
					goto IL_047b;
				}
				_003C_003E1__state = -1;
				RageReaction rageReaction = _003Crage_003E5__3;
				if (_003Crage_003E5__3 != null)
				{
					if (rageReaction._003CLastChoiceIndex_003Ek__BackingField < 0)
					{
						goto IL_047b;
					}
					List<(string, Func<IEnumerator>)> list2 = _003Coptions_003E5__2;
					if (_003Coptions_003E5__2 != null)
					{
						int num = rageReaction._003CLastChoiceIndex_003Ek__BackingField;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ rax_v47 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
						if ((nint)num >= (nint)0)
						{
							goto IL_047b;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
						List<string> list3 = default;
						if (list3 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v89._size (System.Int32) (should have been resolved before IL gen)");
							object obj = default;
							_003C_003E2__current = obj;
							_003C_003E1__state = 2;
							goto IL_050f;
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
				{
					List<(string, Func<IEnumerator>)> list4 = _003C_003E4__this.BuildTalkOptions();
					_003Coptions_003E5__2 = list4;
					_003Crage_003E5__3 = RageReaction.Instance;
					list = (List<string>)(this + 48);
					List<(string, Func<IEnumerator>)> list5 = _003Coptions_003E5__2;
					if (_003Coptions_003E5__2 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v132 @ rax_v18 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
						if ((nint)0 <= (nint)0 || !((UnityEngine.Object)(object)_003Crage_003E5__3 != (UnityEngine.Object)null))
						{
							goto IL_0055;
						}
						List<string> list6 = new List<string>();
						bool flag2 = _003Coptions_003E5__2 == null;
						list = list6;
						if (!flag2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
							nint num2 = 0;
							List<(string, Func<IEnumerator>)>.Enumerator enumerator = default;
							string text2 = default;
							while (enumerator.MoveNext())
							{
								string text = LanguageManager.GetText(text2);
								bool flag3 = list6 == null;
								list = (List<string>)(object)text2;
								if (!flag3)
								{
									int version = list6._version + 1;
									list6._version = version;
									list = (List<string>)(object)list6._items;
									num2 = list6._size;
									if (list6._items != null)
									{
										if (list6._size >= list._size)
										{
											((List<object>)(object)list6).AddWithResize((object)text);
											num2 = 0;
											continue;
										}
										int size = list6._size + 1;
										list6._size = size;
										if (list6._size < list._size)
										{
											continue;
										}
										throw new IndexOutOfRangeException();
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
							}
							enumerator.Dispose();
							string text3 = LanguageManager.GetText("talk_choice_close");
							bool flag4 = list6 == null;
							list = (List<string>)(object)"talk_choice_close";
							if (!flag4)
							{
								list6.Add(text3);
								if (_003Crage_003E5__3 != null)
								{
									IEnumerator enumerator2 = _003Crage_003E5__3.AskChoicesText(list6);
									_003C_003E2__current = enumerator2;
									_003C_003E1__state = 1;
									goto IL_050f;
								}
							}
						}
					}
				}
			}
			goto IL_041d;
			IL_0064:
			return false;
			IL_050f:
			return true;
			IL_041d:
			throw new NullReferenceException();
			IL_047b:
			if (_003C_003E4__this != null)
			{
				goto IL_0055;
			}
			goto IL_041d;
			IL_0055:
			arinRequest.flowRoutine = null;
			goto IL_0064;
		}

		bool IEnumerator.MoveNext()
		{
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
	}

	[CompilerGenerated]
	private static ArinRequest _003CInstance_003Ek__BackingField;

	[Header("Request")]
	[SerializeField]
	private int partsMax;

	[SerializeField]
	private int countPerPartMax;

	[Tooltip("Arin only asks for combos whose rejection chance (with each part's mildest unlocked massage) is at or below this %. Orders she'd refuse herself make no sense")]
	[SerializeField]
	private float maxRejectChance;

	[Tooltip("S gained when the player does exactly what Arin asked (not on the M route)")]
	[SerializeField]
	private float sGain;

	[Tooltip("Relaxation lost when the player asks a dozing Arin (relaxation 90-99) where to massage next")]
	[SerializeField]
	private float dozeAskRelaxationLoss;

	[Header("Hush (before route choice)")]
	[Tooltip("Arousal at or above this makes Arin flustered instead of annoyed when the player cuts her off (choices 2 and 3 are accepted only at or above it)")]
	[SerializeField]
	private float hushHighArousal;

	[Tooltip("M gained when cutting her off with choice 1 (pressure). Only the first time in a session")]
	[SerializeField]
	private float hushMGain;

	[Tooltip("Player bubble 'Talk' label alpha before hover (1 on hover)")]
	[Range(0f, 1f)]
	[SerializeField]
	private float talkIdleAlpha;

	[Tooltip("Player bubble 'Cut her off' label alpha before hover (1 on hover)")]
	[Range(0f, 1f)]
	[SerializeField]
	private float cutIdleAlpha;

	[Header("Timing")]
	[Tooltip("Seconds after the session starts before the first request")]
	[SerializeField]
	private float firstDelay;

	[Tooltip("Pause between Arin's reaction and her next request")]
	[SerializeField]
	private float nextDelay;

	[Tooltip("Wait after the pose change transition ends before the new request")]
	[SerializeField]
	private float poseChangeDelay;

	[Header("Memo (temporary look)")]
	[Tooltip("Position from the top center of the canvas")]
	[SerializeField]
	private Vector2 memoPosition;

	[SerializeField]
	private int memoFontSize;

	[SerializeField]
	private Color memoColor;

	[SerializeField]
	private Color titleColor;

	[SerializeField]
	private Color entryColor;

	[SerializeField]
	private Color doneColor;

	[SerializeField]
	private Color overColor;

	[Tooltip("Memo alpha while the confirmed massage is playing (so the body is easy to see)")]
	[SerializeField]
	private float playingAlpha;

	private readonly List<Entry> entries;

	private const string PoseEntry = "pose";

	private bool poseOrder;

	private bool poseOrderNagged;

	private string trackedPose;

	private float poseEnterTime;

	private float poseBudget;

	private string requestPose;

	private bool active;

	private bool inCombo;

	private Coroutine flowRoutine;

	private Coroutine dimRoutine;

	private int rageAtComboStart;

	private bool comboRejected;

	private bool hiddenForTip;

	private string nextOrderKind;

	private int ignoreStreak;

	private List<(string part, int count)> repeatOrder;

	private bool hushed;

	private bool hushedAuto;

	private bool hushClicked;

	private bool hushMGiven;

	private bool talkedThisTurn;

	private bool wasAsleep;

	private bool wokeFromSleep;

	private Button talkButton;

	private CanvasGroup talkGroup;

	private Text talkLabel;

	private string talkKey;

	private string shownTalkKey;

	private float talkHiddenAt;

	private bool talkHovered;

	private Action onTalkClicked;

	private bool talkShown;

	private bool idleTalkShown;

	private UIManager uiManager;

	[CompilerGenerated]
	private bool _003CIsShowingResult_003Ek__BackingField;

	[CompilerGenerated]
	private bool _003CPoseOrderObeyed_003Ek__BackingField;

	[CompilerGenerated]
	private bool _003CIsSaying_003Ek__BackingField;

	private List<(string part, int count)> fixedOrder;

	private RectTransform memo;

	private CanvasGroup memoGroup;

	private Text memoTitle;

	[CompilerGenerated]
	private string _003CCancelledOrderParts_003Ek__BackingField;

	private bool greeted;

	private string greetingKey;

	private bool targetsHeld;

	private float pausedTimeScale;

	private static BodyPoseController bodyPose;

	public static ArinRequest Instance
	{
		[CompilerGenerated]
		get
		{
			return _003CInstance_003Ek__BackingField;
		}
		[CompilerGenerated]
		private set
		{
			_003CInstance_003Ek__BackingField = value;
		}
	}

	public bool IsShowingResult
	{
		[CompilerGenerated]
		get
		{
			return _003CIsShowingResult_003Ek__BackingField;
		}
		[CompilerGenerated]
		private set
		{
			_003CIsShowingResult_003Ek__BackingField = value;
		}
	}

	public bool HasOrder
	{
		get
		{
			if (!active)
			{
				return false;
			}
			return !inCombo;
		}
	}

	public bool HasPoseOrder
	{
		get
		{
			if (!active)
			{
				return false;
			}
			return poseOrder;
		}
	}

	public bool PoseOrderObeyed
	{
		[CompilerGenerated]
		get
		{
			return _003CPoseOrderObeyed_003Ek__BackingField;
		}
		[CompilerGenerated]
		private set
		{
			_003CPoseOrderObeyed_003Ek__BackingField = value;
		}
	}

	public RectTransform VisibleMemo
	{
		get
		{
			if (!((UnityEngine.Object)(object)memo != (UnityEngine.Object)null))
			{
				goto IL_00f1;
			}
			if (memo != null)
			{
				GameObject gameObject = ((Component)memo).gameObject;
				if (gameObject != null)
				{
					if (gameObject.activeInHierarchy)
					{
						if (memoGroup == null)
						{
							goto IL_00f3;
						}
						float alpha = memoGroup.alpha;
						if (!(alpha < 1f))
						{
							return memo;
						}
					}
					goto IL_00f1;
				}
			}
			goto IL_00f3;
			IL_00f3:
			return (RectTransform)(object)new NullReferenceException();
			IL_00f1:
			return null;
		}
	}

	public bool IsBusy
	{
		get
		{
			bool flag = flowRoutine != null;
			bool result = true;
			if (!flag)
			{
				result = _003CIsShowingResult_003Ek__BackingField;
			}
			return result;
		}
	}

	public bool IsSaying
	{
		[CompilerGenerated]
		get
		{
			return _003CIsSaying_003Ek__BackingField;
		}
		[CompilerGenerated]
		private set
		{
			_003CIsSaying_003Ek__BackingField = value;
		}
	}

	private static MassageState Session
	{
		get
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if (MassageStateManager.Instance != null)
			{
				return massageStateManager._003CState_003Ek__BackingField;
			}
			return (MassageState)(object)new NullReferenceException();
		}
	}

	private static bool IsAsleep
	{
		get
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if (MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager._003CState_003Ek__BackingField;
				if (massageStateManager._003CState_003Ek__BackingField != null)
				{
					bool flag = massageState.relaxation < 100f;
					return !flag;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	private bool PoseOrderDue
	{
		get
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F7C]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (trackedPose == null || !(trackedPose != "3"))
			{
				return false;
			}
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if (MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager._003CState_003Ek__BackingField;
				if (massageStateManager._003CState_003Ek__BackingField != null)
				{
					float num = poseEnterTime - massageState.time;
					float num2 = poseBudget * 60f;
					float num3 = num * 60f;
					float num4 = num2 - 0.5f;
					bool flag = num3 < num4;
					return !flag;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public static bool WillReactAfterCombo
	{
		get
		{
			bool flag = (UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			if (_003CInstance_003Ek__BackingField != null)
			{
				return _003CInstance_003Ek__BackingField.WillJudge();
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public string CancelledOrderParts
	{
		[CompilerGenerated]
		get
		{
			return _003CCancelledOrderParts_003Ek__BackingField;
		}
		[CompilerGenerated]
		private set
		{
			_003CCancelledOrderParts_003Ek__BackingField = value;
		}
	}

	public static bool HoldsTargets
	{
		get
		{
			if ((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField != (UnityEngine.Object)null)
			{
				ArinRequest arinRequest = _003CInstance_003Ek__BackingField;
				if (_003CInstance_003Ek__BackingField == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				if (arinRequest.targetsHeld && !SRouteMassage.IsOn)
				{
					bool isOn = MRouteMassage.IsOn;
					return (byte)((isOn ? 1u : 0u) ^ 1u) != 0;
				}
			}
			return false;
		}
	}

	private static bool IsDozing
	{
		get
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if (MassageStateManager.Instance != null)
			{
				MassageState massageState = massageStateManager._003CState_003Ek__BackingField;
				if (massageStateManager._003CState_003Ek__BackingField != null)
				{
					bool flag = MassageState.IsDozingOrAsleep(massageState.relaxation);
					if (!flag)
					{
						return flag;
					}
					MassageStateManager massageStateManager2 = MassageStateManager.Instance;
					if (MassageStateManager.Instance != null)
					{
						MassageState massageState2 = massageStateManager2._003CState_003Ek__BackingField;
						if (massageStateManager2._003CState_003Ek__BackingField != null)
						{
							return massageState2.relaxation < 100f;
						}
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	private static BodyPoseController BodyPose
	{
		get
		{
			if ((UnityEngine.Object)(object)bodyPose != (UnityEngine.Object)null)
			{
				return bodyPose;
			}
			return bodyPose = Object.FindFirstObjectByType<BodyPoseController>();
		}
	}

	public void SetFixedOrder(List<(string part, int count)> order)
	{
		fixedOrder = order;
	}

	private void Awake()
	{
		_003CInstance_003Ek__BackingField = this;
		Action b = HandleSelectionChanged;
		Delegate obj = ActionOrderManager.SelectionChanged;
		Delegate obj5 = default;
		while (true)
		{
			Delegate obj2 = Delegate.Combine(obj, b);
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
			nint num = (nint)typeof(ActionOrderManager);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v170 @ rax_v11 (Il2CppClass<ActionOrderManager>)+B8]");
			object obj4 = (nint)0 + (nint)8;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
			bool flag3 = (object)obj5 != obj;
			obj = obj5;
			if (!flag3)
			{
				Action value = RefreshMemo;
				LanguageManager.OnLanguageChanged += value;
				return;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
	}

	private void OnDestroy()
	{
		Action value = HandleSelectionChanged;
		Delegate obj = ActionOrderManager.SelectionChanged;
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
			nint num = (nint)typeof(ActionOrderManager);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v152 @ rax_v8 (Il2CppClass<ActionOrderManager>)+B8]");
			object obj4 = (nint)0 + (nint)8;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
			bool flag3 = (object)obj5 != obj;
			obj = obj5;
			if (!flag3)
			{
				Action value2 = RefreshMemo;
				LanguageManager.OnLanguageChanged -= value2;
				if ((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField == (UnityEngine.Object)(object)this)
				{
					_003CInstance_003Ek__BackingField = null;
				}
				if (!(pausedTimeScale < 0f))
				{
					Time.timeScale = pausedTimeScale;
					pausedTimeScale = -1f;
				}
				return;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
	}

	private void Start()
	{
		BuildMemo();
		UIManager uIManager = Object.FindFirstObjectByType<UIManager>();
		uiManager = uIManager;
		string prefix = GreetingPrefix();
		string text = RandomKey(prefix);
		greetingKey = text;
		IEnumerator enumerator = IssueRoutine(firstDelay);
		Coroutine val = ((MonoBehaviour)this).StartCoroutine(enumerator);
		flowRoutine = val;
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		bool uncomfortable;
		if (nowPlayer.lastMassageResult != "C" && nowPlayer.lastMassageResult != "F")
		{
			bool flag = nowPlayer.lastMassageResult == "rage";
			uncomfortable = flag;
		}
		else
		{
			uncomfortable = true;
		}
		_003CStartFace_003Ed__93 obj = new _003CStartFace_003Ed__93(0);
		obj.uncomfortable = uncomfortable;
		obj.greetingKey = greetingKey;
		Coroutine val2 = ((MonoBehaviour)this).StartCoroutine((IEnumerator)obj);
	}

	[IteratorStateMachine(typeof(_003CStartFace_003Ed__93))]
	private IEnumerator StartFace(bool uncomfortable, string greetingKey)
	{
		_003CStartFace_003Ed__93 obj = new _003CStartFace_003Ed__93(0);
		if (obj != null)
		{
			obj.uncomfortable = uncomfortable;
			obj.greetingKey = greetingKey;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private static string GreetingFace(string partKey)
	{
		if (partKey != null)
		{
			BodyPoseController bodyPoseController = BodyPose;
			if ((UnityEngine.Object)(object)bodyPoseController != (UnityEngine.Object)null)
			{
				BodyPoseController bodyPoseController2 = BodyPose;
				if (bodyPoseController2 != null)
				{
					return bodyPoseController2.FindNewFace(partKey);
				}
				return (string)(object)new NullReferenceException();
			}
		}
		return null;
	}

	[IteratorStateMachine(typeof(_003CGreetingRoutine_003Ed__95))]
	private IEnumerator GreetingRoutine(string key)
	{
		_003CGreetingRoutine_003Ed__95 obj = new _003CGreetingRoutine_003Ed__95(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.key = key;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private unsafe void LateUpdate()
	{
		if (!((UnityEngine.Object)(object)memo != (UnityEngine.Object)null))
		{
			return;
		}
		bool flag = memo == null;
		Object val = null;
		nint num = unchecked((nint)null);
		float num2 = default;
		List<object>.Enumerator enumerator;
		nint num14;
		if (!flag)
		{
			GameObject gameObject = ((Component)memo).gameObject;
			bool flag2 = gameObject == null;
			val = null;
			num = unchecked((nint)null);
			if (!flag2)
			{
				if (!gameObject.activeSelf)
				{
					return;
				}
				bool flag3 = memo == null;
				val = null;
				num = unchecked((nint)null);
				if (!flag3)
				{
					Transform parent = ((Transform)memo).parent;
					bool flag4 = parent == null;
					val = (UnityEngine.Object)(object)typeof(RectTransform);
					num = unchecked((nint)null);
					if (!flag4)
					{
						bool flag5 = (object)((object)parent).GetType() != typeof(RectTransform);
						Transform val2 = null;
						if (!flag5)
						{
							val2 = parent;
						}
						bool flag6 = val2 == null;
						RectTransform typeFromHandle = (RectTransform)(object)typeof(RectTransform);
						num = unchecked((nint)null);
						if (flag6)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							return;
						}
						Rect rect = ((RectTransform)val2).rect;
						float num3 = default;
						num2 = num3 * 0.5f;
						float num4 = rect.m_XMin + num2;
						bool flag7 = memo == null;
						val = (UnityEngine.Object)(object)memo;
						num = unchecked((nint)null);
						if (!flag7)
						{
							Rect rect2 = memo.rect;
							num2 = rect2.m_XMin;
							bool flag8 = memo == null;
							val = (UnityEngine.Object)(object)memo;
							num = unchecked((nint)null);
							if (!flag8)
							{
								Vector2 pivot = memo.pivot;
								object obj2 = default;
								object obj = pivot * obj2;
								float num5 = num4 + (float)memoPosition;
								float num6 = num5 - (float)obj;
								Rect rect3 = ((RectTransform)val2).rect;
								float num7 = num3 + num3;
								float num8 = num7;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ArinRequest)+54]");
								float num9 = num8 + 0f;
								bool flag9 = memo == null;
								num2 = num3;
								val = (UnityEngine.Object)(object)memo;
								num = unchecked((nint)null);
								if (!flag9)
								{
									Rect rect4 = memo.rect;
									float num10 = num9 - rect4.m_Height;
									val = (UnityEngine.Object)(object)SubPoseTogglePill.All;
									bool flag10 = SubPoseTogglePill.All == null;
									num2 = num3;
									num = unchecked((nint)null);
									if (!flag10)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
										float num12 = default;
										float num11 = num12;
										float num13 = 0f;
										List<object>.Enumerator enumerator2 = default;
										enumerator = enumerator2;
										num = 0;
										List<object>.Enumerator enumerator3 = default;
										object obj3 = default;
										float num17 = default;
										float num18 = default;
										object obj4 = default;
										float num19 = default;
										float num20 = default;
										object obj6 = default;
										object obj8 = default;
										while (enumerator3.MoveNext())
										{
											bool flag11 = (UnityEngine.Object)(object)num12 != (UnityEngine.Object)null;
											num = unchecked((nint)null);
											if (!flag11)
											{
												continue;
											}
											bool flag12 = num12 == 0f;
											num2 = (float)enumerator;
											typeFromHandle = null;
											num = unchecked((nint)null);
											if (!flag12)
											{
												bool ownerVisible = ((SubPoseTogglePill)num12).OwnerVisible;
												bool flag13 = !ownerVisible;
												num = unchecked((nint)null);
												if (flag13)
												{
													continue;
												}
												Transform transform = ((Component)num12).transform;
												bool flag14 = transform == null;
												num14 = (nint)typeof(RectTransform);
												num = unchecked((nint)null);
												if (flag14)
												{
													num2 = (float)enumerator;
													typeFromHandle = (RectTransform)(object)num14;
													throw new NullReferenceException();
												}
												bool flag15 = (object)((object)transform).GetType() != typeof(RectTransform);
												Transform val3 = null;
												if (!flag15)
												{
													val3 = transform;
												}
												bool flag16 = val3 == null;
												num2 = (float)enumerator;
												typeFromHandle = (RectTransform)(object)typeof(RectTransform);
												num = unchecked((nint)null);
												NullReferenceException ex = (NullReferenceException)(object)transform;
												if (!flag16)
												{
													Transform parent2 = val3.parent;
													Vector3 localPosition = val3.localPosition;
													Rect rect5 = ((RectTransform)val3).rect;
													num11 = rect5.m_XMin;
													float num15 = (float)obj3 + num3;
													float num16 = localPosition.x + rect5.m_XMin;
													bool flag17 = parent2 == null;
													num2 = num3;
													typeFromHandle = (RectTransform)(object)val3;
													num = unchecked((nint)null);
													if (!flag17)
													{
														Vector3 val4 = parent2.TransformPoint(num17);
														Vector3 val5 = val2.InverseTransformPoint(num18);
														Transform parent3 = val3.parent;
														Vector3 localPosition2 = val3.localPosition;
														Rect rect6 = ((RectTransform)val3).rect;
														num16 = num3 + rect6.m_XMin;
														num11 = num3 + num3;
														num15 = (float)obj4 + num11;
														num2 = localPosition2.x + num16;
														bool flag18 = parent3 == null;
														object obj5 = 0;
														typeFromHandle = (RectTransform)(object)val3;
														num = unchecked((nint)null);
														if (!flag18)
														{
															Vector3 val6 = parent3.TransformPoint(num19);
															Vector3 val7 = val2.InverseTransformPoint(num20);
															object obj7;
															if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num9) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6))
															{
																obj7 = 0;
															}
															else
															{
																bool flag19 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj8) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num10);
																float num21 = (float)obj8 - num10;
																bool flag20 = num21 == 0f;
																bool flag21 = !flag19;
																bool flag22 = !flag20;
																obj7 = flag22 & flag21;
															}
															Rect rect7 = ((RectTransform)val2).rect;
															float num22 = num3 * 0.5f;
															float num23 = num22 + rect7.m_XMin;
															float num24 = val5.x + val7.x;
															enumerator = (List<object>.Enumerator)(num24 * 0.5f);
															num11 = num23 + (float)memoPosition;
															bool flag23 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num11) <= System.Runtime.CompilerServices.Unsafe.As<List<object>.Enumerator, UIntPtr>(ref enumerator);
															object obj9 = 0;
															if (!flag23)
															{
																obj9 = obj7;
															}
															bool flag24 = obj9 == null;
															obj5 = 0;
															num16 = val7.x;
															num = unchecked((nint)null);
															if (!flag24)
															{
																float num25 = val7.x + 16f;
																num16 = num25 - num6;
																if (!(num13 > num16))
																{
																	num13 = num16;
																}
																obj5 = 0;
																num = unchecked((nint)null);
															}
															continue;
														}
														throw new NullReferenceException();
													}
													ex = new NullReferenceException();
												}
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
											}
											throw new NullReferenceException();
										}
										((List<SubPoseTogglePill>.Enumerator*)(&enumerator3))->Dispose();
										bool flag25 = memo == null;
										num2 = (float)enumerator;
										val = (UnityEngine.Object)(object)0;
										if (!flag25)
										{
											Vector2 anchoredPosition = memo.anchoredPosition;
											memo.anchoredPosition = (Vector2)num3;
											return;
										}
									}
								}
							}
						}
					}
				}
			}
		}
		enumerator = (List<object>.Enumerator)num2;
		num14 = (nint)val;
		throw new NullReferenceException();
	}

	private void Update()
	{
		bool flag;
		if (!((UnityEngine.Object)(object)ActionOrderManager.Instance != (UnityEngine.Object)null))
		{
			flag = false;
		}
		else
		{
			ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
			flag = actionOrderManager._003CIsConfirming_003Ek__BackingField;
		}
		if (wasAsleep)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager._003CState_003Ek__BackingField;
			bool flag2 = massageState.relaxation < 100f;
			bool flag3 = !flag;
			bool flag4 = false;
			if (!flag3)
			{
				flag4 = flag2;
			}
			if (flag4)
			{
				wokeFromSleep = true;
			}
		}
		MassageStateManager massageStateManager2 = MassageStateManager.Instance;
		MassageState massageState2 = massageStateManager2._003CState_003Ek__BackingField;
		bool flag5 = massageState2.relaxation < 100f;
		bool flag6 = !flag5;
		wasAsleep = flag6;
		TrackPose();
		UpdateIdleTalkButton();
		FadeTalkButton();
		if (!active || inCombo)
		{
			return;
		}
		bool isShowing = TipToast.IsShowing;
		if (isShowing != hiddenForTip)
		{
			float target = ((!(hiddenForTip = TipToast.IsShowing)) ? 1f : 0f);
			FadeMemo(target);
		}
		BodyPoseController bodyPoseController = BodyPose;
		if ((UnityEngine.Object)(object)bodyPoseController != (UnityEngine.Object)null)
		{
			string currentPosePath = bodyPoseController.CurrentPosePath;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F9A]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag7 = currentPosePath.StartsWith("2-");
			bool flag8 = !flag7;
			string text = currentPosePath;
			if (!flag8)
			{
				text = "2";
			}
			if (text != requestPose)
			{
				Cancel();
				string line = RandomLine("request_pose_change");
				_003CSayThenIssue_003Ed__118 obj = new _003CSayThenIssue_003Ed__118(0);
				obj._003C_003E4__this = this;
				obj.line = line;
				obj.delay = poseChangeDelay;
				Restart(obj);
			}
		}
	}

	private void TrackPose()
	{
		BodyPoseController bodyPoseController = BodyPose;
		if (!((UnityEngine.Object)(object)bodyPoseController != (UnityEngine.Object)null) || !((UnityEngine.Object)(object)MassageStateManager.Instance != (UnityEngine.Object)null))
		{
			return;
		}
		string currentPosePath = bodyPoseController.CurrentPosePath;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F9A]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		bool flag = currentPosePath.StartsWith("2-");
		bool flag2 = !flag;
		string text = currentPosePath;
		if (!flag2)
		{
			text = "2";
		}
		if (text != trackedPose)
		{
			trackedPose = text;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v224 @ rax_v17+18]");
			poseEnterTime = 0f;
			object obj;
			if (text == "1")
			{
				obj = 3;
			}
			else
			{
				bool flag3 = text == "2";
				bool flag4 = !flag3;
				bool flag5 = !flag4;
				obj = (flag5 ? 1 : 0) + 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v98 @ rax_v21+18]");
			float num = 0f / (float)obj;
			poseBudget = num;
		}
	}

	public unsafe void BeginCombo()
	{
		talkedThisTurn = false;
		if (!active)
		{
			return;
		}
		inCombo = true;
		comboRejected = false;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager._003CState_003Ek__BackingField;
		rageAtComboStart = massageState.rageCount;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		object obj = default;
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
				_ = 0;
				continue;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			FadeMemo(playingAlpha);
			return;
		}
		throw new NullReferenceException();
	}

	public void OnActionPlayed(string part, bool rejected)
	{
		object obj = inCombo & rejected;
		if (obj != null)
		{
			comboRejected = true;
		}
		bool flag = inCombo;
		bool flag2 = rejected;
		if (!flag)
		{
			flag2 = true;
		}
		if (flag2)
		{
			return;
		}
		Predicate<Entry> match = (Predicate<object>)((Entry e) =>
		{
			if (e == null)
			{
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			return e.part == part;
		});
		Entry entry = entries.Find(match);
		if (entry != null)
		{
			int played = entry.played + 1;
			entry.played = played;
		}
	}

	[IteratorStateMachine(typeof(_003CNagBeforeCombo_003Ed__103))]
	public IEnumerator NagBeforeCombo()
	{
		_003CNagBeforeCombo_003Ed__103 obj = new _003CNagBeforeCombo_003Ed__103(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private bool WillJudge()
	{
		if (active && inCombo && !poseOrder)
		{
			bool isAsleep = IsAsleep;
			if (!isAsleep && comboRejected == isAsleep)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
				MassageState massageState = default;
				if (massageState != null)
				{
					if (massageState.IsSessionOver)
					{
						goto IL_015a;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
					object obj = default;
					if (obj != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v52 @ rax_v9+4C]");
						if ((nint)0 > (nint)rageAtComboStart)
						{
							goto IL_015a;
						}
						DataManager instance = DataManager.instance;
						if (DataManager.instance != null)
						{
							PlayerData nowPlayer = instance.nowPlayer;
							if (instance.nowPlayer != null)
							{
								return nowPlayer.smChoice == 0;
							}
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}
		goto IL_015a;
		IL_015a:
		return false;
	}

	public void OnControlsRestored()
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager._003CState_003Ek__BackingField;
		if (massageState.relaxation < 100f)
		{
			if (~(active ? 1u : 0u) == 0 && inCombo)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v54 @ rax_v16+4C]");
				if ((nint)0 > (nint)rageAtComboStart)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rax_v17+64]");
					_ = (nint)0 + (nint)1;
					Cancel();
					goto IL_01d7;
				}
			}
			if (active)
			{
				if (inCombo)
				{
					if (poseOrder)
					{
						inCombo = false;
						FadeMemo(1f);
						return;
					}
					if (!active)
					{
						goto IL_01b5;
					}
					if (inCombo)
					{
						Judge();
						return;
					}
				}
				if (active)
				{
					return;
				}
			}
		}
		else if (~(active ? 1u : 0u) == 0)
		{
			Cancel();
		}
		goto IL_01b5;
		IL_01b5:
		if (flowRoutine != null)
		{
			return;
		}
		goto IL_01d7;
		IL_01d7:
		IEnumerator routine = IssueRoutine(nextDelay);
		Restart(routine);
	}

	public void OnComboFinished()
	{
		if (WillJudge())
		{
			Judge();
		}
	}

	private unsafe void Judge()
	{
		Predicate<Entry> match = _003C_003Ec._003C_003E9__109_0;
		if (_003C_003Ec._003C_003E9__109_0 == null)
		{
			match = (_003C_003Ec._003C_003E9__109_0 = (Predicate<object>)((Entry e) =>
			{
				if (e == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				object obj = e.played - e.wanted;
				return obj == null;
			}));
		}
		bool flag = entries.TrueForAll(match);
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager._003CState_003Ek__BackingField;
		int requestsGiven = massageState.requestsGiven + 1;
		massageState.requestsGiven = requestsGiven;
		if (flag)
		{
			MassageStateManager massageStateManager2 = MassageStateManager.Instance;
			MassageState massageState2 = massageStateManager2._003CState_003Ek__BackingField;
			int requestsObeyed = massageState2.requestsObeyed + 1;
			massageState2.requestsObeyed = requestsObeyed;
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			if (nowPlayer.smChoice != 2)
			{
				DataManager instance2 = DataManager.instance;
				instance2.nowPlayer.AddS(sGain);
				Object.FindFirstObjectByType<UIManager>()?.UpdateSM();
			}
		}
		active = false;
		_003CIsShowingResult_003Ek__BackingField = flag;
		IEnumerator enumerator = MemoResultRoutine(flag);
		Coroutine val = ((MonoBehaviour)this).StartCoroutine(enumerator);
		if (!flag)
		{
			int num = ignoreStreak + 1;
			ignoreStreak = num;
			Converter<object, (object, int)> converter = (Converter<object, (object, int)>)(object)_003C_003Ec._003C_003E9__109_1;
			if (_003C_003Ec._003C_003E9__109_1 == null)
			{
				converter = (Converter<object, (object, int)>)(object)(_003C_003Ec._003C_003E9__109_1 = (Entry e) =>
				{
					IntPtr intPtr = default;
					if (intPtr == (IntPtr)0)
					{
						NullReferenceException ex = new NullReferenceException();
						return ((string, int))ex;
					}
					_003C_003Ec obj = (_003C_003Ec)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+10]");
					nint num2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+18]");
					System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)_003C_003Ec._003C_003E9, ((string)num2, 0));
					return ((string, int))_003C_003Ec._003C_003E9;
				});
			}
			List<(object, int)> list = ((List<object>)(object)entries).ConvertAll(converter);
			repeatOrder = (List<(string part, int count)>)(object)list;
			bool flag2 = ignoreStreak < 2;
			string text = "ignore";
			if (!flag2)
			{
				text = "ignore_again";
			}
			nextOrderKind = text;
		}
		else
		{
			ignoreStreak = 0;
			repeatOrder = null;
			nextOrderKind = "obey";
		}
		IEnumerator routine = IssueRoutine(nextDelay);
		Restart(routine);
	}

	private void ResetOrderLine()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F83]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		nextOrderKind = "first";
		ignoreStreak = 0;
		repeatOrder = null;
	}

	public bool CancelForNext()
	{
		if (flowRoutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(flowRoutine);
			flowRoutine = null;
		}
		bool flag = !active;
		_003CPoseOrderObeyed_003Ek__BackingField = false;
		if (!flag && !inCombo)
		{
			if (!poseOrder)
			{
				string text = RequestList();
				_003CCancelledOrderParts_003Ek__BackingField = text;
				Cancel();
				return true;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
			object obj = default;
			if (obj != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v127 @ rax_v4+64]");
				_ = (nint)0 + (nint)1;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
				object obj2 = default;
				if (obj2 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v141 @ rax_v7+68]");
					_ = (nint)0 + (nint)1;
					active = false;
					poseOrder = false;
					ResetOrderLine();
					_003CIsShowingResult_003Ek__BackingField = true;
					IEnumerator enumerator = MemoResultRoutine(obeyed: true);
					Coroutine val = ((MonoBehaviour)this).StartCoroutine(enumerator);
					goto IL_018c;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
		goto IL_018c;
		IL_018c:
		return false;
	}

	public void IssueAfterPoseChange()
	{
		IEnumerator routine = IssueRoutine(poseChangeDelay);
		Restart(routine);
	}

	private void Restart(IEnumerator routine)
	{
		if (flowRoutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(flowRoutine);
		}
		if (!(pausedTimeScale < 0f))
		{
			Time.timeScale = pausedTimeScale;
			pausedTimeScale = -1f;
		}
		Coroutine val = ((MonoBehaviour)this).StartCoroutine(routine);
		flowRoutine = val;
	}

	[IteratorStateMachine(typeof(_003CSayThenIssue_003Ed__118))]
	private IEnumerator SayThenIssue(string line, float delay)
	{
		_003CSayThenIssue_003Ed__118 obj = new _003CSayThenIssue_003Ed__118(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.line = line;
			obj.delay = delay;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private static string GreetingPrefix()
	{
		DataManager instance = DataManager.instance;
		if (DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				int affectionLevel = MassageState.GetAffectionLevel(nowPlayer.affection);
				if ((nowPlayer.lastMassageResult != "F" && !(nowPlayer.lastMassageResult == "rage")) || affectionLevel > 2)
				{
					if (!(nowPlayer.lastMassageResult != "C") || !(nowPlayer.lastMassageResult != "F") || nowPlayer.lastMassageResult == "rage")
					{
						string text = LanguageManager.GetText("arin_greet_bad_1");
						if (!(text == "arin_greet_bad_1"))
						{
							return "arin_greet_bad";
						}
					}
					if (affectionLevel < 4)
					{
						switch (affectionLevel)
						{
						default:
						{
							bool flag = nowPlayer.arinVisitCount < 3;
							string result = "arin_greet_low";
							if (!flag)
							{
								result = "arin_greet_low_return";
							}
							return result;
						}
						case 2:
							return "arin_greet_lv2";
						case 3:
							return "arin_greet_mid";
						}
					}
					return "arin_greet_high";
				}
				return "arin_greet_f";
			}
		}
		return (string)(object)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CIssueRoutine_003Ed__122))]
	private IEnumerator IssueRoutine(float delay)
	{
		_003CIssueRoutine_003Ed__122 obj = new _003CIssueRoutine_003Ed__122(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.delay = delay;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private void ReleaseTargets()
	{
		if (targetsHeld)
		{
			targetsHeld = false;
			BodyPose?.ShowCurrentTargets();
		}
	}

	[IteratorStateMachine(typeof(_003CDozeChoice_003Ed__129))]
	private IEnumerator DozeChoice()
	{
		_003CDozeChoice_003Ed__129 obj = new _003CDozeChoice_003Ed__129(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private string OrderKey()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F8A]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		string prefix = "arin_request_" + nextOrderKind;
		string text = RouteKey(prefix);
		if (text == null)
		{
			return RouteKey("arin_request_first");
		}
		return text;
	}

	private static string OrderFace(string key)
	{
		string text;
		if (key != null)
		{
			BodyPoseController bodyPoseController = BodyPose;
			if ((UnityEngine.Object)(object)bodyPoseController != (UnityEngine.Object)null)
			{
				int num = key.LastIndexOf('_');
				BodyPoseController bodyPoseController2 = BodyPose;
				if (bodyPoseController2 != null)
				{
					text = bodyPoseController2.FindNewFace(key);
					if (text != null)
					{
						goto IL_0149;
					}
					if (num <= 0)
					{
						goto IL_0114;
					}
					BodyPoseController bodyPoseController3 = BodyPose;
					string name = key.Substring(0, num);
					if (bodyPoseController3 != null)
					{
						return bodyPoseController3.FindNewFace(name);
					}
				}
				return (string)(object)new NullReferenceException();
			}
		}
		goto IL_0114;
		IL_0114:
		text = null;
		goto IL_0149;
		IL_0149:
		return text;
	}

	private bool CanIssue(bool waitTip = true)
	{
		Object val = (UnityEngine.Object)(object)ActionOrderManager.Instance;
		bool flag = (UnityEngine.Object)(object)ActionOrderManager.Instance == (UnityEngine.Object)null;
		if (!flag)
		{
			if (ActionOrderManager.Instance == null)
			{
				goto IL_034e;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v49 @ rbx_v1 (UnityEngine.Object)+20]");
			if ((nint)0 == (flag ? 1 : 0) && !SRouteMassage.IsOn && !MRouteMassage.IsOn)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
				MassageState massageState = default;
				if (massageState == null)
				{
					goto IL_034e;
				}
				if (!massageState.IsSessionOver && !IsAsleep)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
					Object val2 = default;
					if (val2 != (UnityEngine.Object)null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
						object obj = default;
						if (obj == null)
						{
							goto IL_034e;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rax_v40+B0]");
						if ((nint)0 != 0)
						{
							goto IL_0348;
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
					Object val3 = default;
					if (!(val3 != (UnityEngine.Object)null))
					{
						goto IL_0247;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
					object obj2 = default;
					if (obj2 == null)
					{
						goto IL_034e;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v109 @ rax_v37+20]");
					if ((nint)0 == 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
						object obj3 = default;
						if (obj3 == null)
						{
							goto IL_034e;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v110 @ rax_v38+D9]");
						if ((nint)0 == 0)
						{
							goto IL_0247;
						}
					}
				}
			}
		}
		goto IL_0348;
		IL_0348:
		return false;
		IL_034e:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
		IL_0247:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
		Object val4 = default;
		if (val4 != (UnityEngine.Object)null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
			SleepCutController sleepCutController = default;
			if (sleepCutController == null)
			{
				goto IL_034e;
			}
			if (sleepCutController.IsOpen)
			{
				goto IL_0348;
			}
		}
		bool blocksOrders = MassageTutorial.BlocksOrders;
		if (!blocksOrders && _003CIsShowingResult_003Ek__BackingField == blocksOrders && (!waitTip || !TipToast.IsShowing))
		{
			BodyPoseController bodyPoseController = BodyPose;
			return (UnityEngine.Object)(object)bodyPoseController != (UnityEngine.Object)null;
		}
		goto IL_0348;
	}

	[IteratorStateMachine(typeof(_003CSay_003Ed__133))]
	private IEnumerator Say(string line)
	{
		_003CSay_003Ed__133 obj = new _003CSay_003Ed__133(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.line = line;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CSayOrder_003Ed__134))]
	private IEnumerator SayOrder(string line, string face = null)
	{
		_003CSayOrder_003Ed__134 obj = new _003CSayOrder_003Ed__134(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.line = line;
			obj.face = face;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CCutRoutine_003Ed__135))]
	private IEnumerator CutRoutine(RageReaction rage)
	{
		_003CCutRoutine_003Ed__135 obj = new _003CCutRoutine_003Ed__135(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.rage = rage;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CSayParts_003Ed__136))]
	private IEnumerator SayParts(RageReaction rage, string key, string arg = null)
	{
		_003CSayParts_003Ed__136 obj = new _003CSayParts_003Ed__136(0);
		if (obj != null)
		{
			obj.rage = rage;
			obj.key = key;
			obj.arg = arg;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private void PauseForChoice(bool pause)
	{
		if (pause)
		{
			if (0f > pausedTimeScale)
			{
				float timeScale = Time.timeScale;
				pausedTimeScale = timeScale;
				Time.timeScale = 0f;
			}
		}
		else if (!(pausedTimeScale < 0f))
		{
			Time.timeScale = pausedTimeScale;
			pausedTimeScale = -1f;
		}
	}

	[IteratorStateMachine(typeof(_003CHush_003Ed__139))]
	private IEnumerator Hush(RageReaction rage)
	{
		_003CHush_003Ed__139 obj = new _003CHush_003Ed__139(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.rage = rage;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private unsafe List<(string, Func<IEnumerator>)> BuildTalkOptions()
	{
		List<(string, Func<IEnumerator>)> list = new List<(string, Func<IEnumerator>)>();
		RageReaction rage = RageReaction.Instance;
		if ((UnityEngine.Object)(object)rage != (UnityEngine.Object)null && !MassageTutorial.IsGuiding)
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			if (nowPlayer.smChoice == 0 && !talkedThisTurn)
			{
				bool flag = !active;
				(string, Func<IEnumerator>) tuple2 = default;
				(string, Func<IEnumerator>) tuple = tuple2;
				(string, Func<IEnumerator>) tuple3 = default;
				if (!flag)
				{
					bool flag2 = inCombo;
					tuple = tuple2;
					if (!flag2)
					{
						Func<IEnumerator> item = () => (IEnumerator)((this != null) ? ((object)Hush(rage)) : ((object)new NullReferenceException()));
						tuple2 = ("talk_choice_hush", item);
						System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)list, ((string)(&tuple3), (Func<IEnumerator>)0));
						tuple3 = ((string, Func<IEnumerator>))0;
						tuple = ((string, Func<IEnumerator>))0;
					}
				}
				if (!hushed)
				{
					if (!active || !poseOrder || !poseOrderNagged)
					{
						goto IL_021e;
					}
					Func<IEnumerator> item2 = PoseResumeRoutine;
					tuple = ("talk_choice_resume", item2);
				}
				else
				{
					Func<IEnumerator> item3 = ResumeRoutine;
					tuple = ("talk_choice_resume", item3);
					if (list == null)
					{
						return (List<(string, Func<IEnumerator>)>)(object)new NullReferenceException();
					}
				}
				list.Add(((string, Func<IEnumerator>))(&tuple3));
			}
		}
		goto IL_021e;
		IL_021e:
		return list;
	}

	private void UpdateIdleTalkButton()
	{
		Object val = (UnityEngine.Object)(object)RageReaction.Instance;
		object obj5;
		if (flowRoutine == null && !_003CIsSaying_003Ek__BackingField && CanIssue())
		{
			if ((UnityEngine.Object)(object)uiManager != (UnityEngine.Object)null)
			{
				UIManager uIManager = uiManager;
				if (uIManager._003CIsChangingPose_003Ek__BackingField)
				{
					goto IL_01fd;
				}
			}
			if ((UnityEngine.Object)(object)RageReaction.Instance != (UnityEngine.Object)null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ rdi_v1 (UnityEngine.Object)+38]");
				if ((UnityEngine.Object)(object)0 != (UnityEngine.Object)null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v62 @ rdi_v1 (UnityEngine.Object)+38]");
					object obj = 0;
					object obj2 = obj;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v499 @ rdx_v18+5D8] (should have been resolved before IL gen)");
					string value = default;
					if (string.IsNullOrEmpty(value))
					{
						List<(string, Func<IEnumerator>)> list = BuildTalkOptions();
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v36 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
						nint num = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v36 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
						object obj3 = num ^ 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v36 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
						object obj4 = 0 & obj3;
						bool flag = (nint)obj4 < 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v36 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
						bool flag2 = (nint)0 < (nint)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v175 @ rax_v36 (System.Collections.Generic.List`1<System.ValueTuple`2<System.String, System.Func`1<System.Collections.IEnumerator>>>)+18]");
						bool flag3 = (nint)0 == 0;
						bool flag4 = flag2 == flag;
						bool flag5 = !flag3;
						obj5 = flag5 & flag4;
						goto IL_0305;
					}
				}
			}
		}
		goto IL_01fd;
		IL_01fd:
		obj5 = 0;
		goto IL_0305;
		IL_0305:
		if (obj5 != null)
		{
			if (!talkShown)
			{
				Action action = () =>
				{
					Restart(new _003CTalkRoutine_003Ed__142(0)
					{
						_003C_003E4__this = this
					});
				};
				if ((UnityEngine.Object)(object)talkButton == (UnityEngine.Object)null)
				{
					BuildTalkButton();
				}
				if ((UnityEngine.Object)(object)talkButton != (UnityEngine.Object)null)
				{
					talkKey = "talk_button";
					onTalkClicked = action;
					talkShown = true;
				}
				idleTalkShown = true;
			}
		}
		else if (idleTalkShown)
		{
			talkShown = false;
			onTalkClicked = null;
		}
	}

	[IteratorStateMachine(typeof(_003CTalkRoutine_003Ed__142))]
	private IEnumerator TalkRoutine()
	{
		_003CTalkRoutine_003Ed__142 obj = new _003CTalkRoutine_003Ed__142(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CPoseResumeRoutine_003Ed__143))]
	private IEnumerator PoseResumeRoutine()
	{
		_003CPoseResumeRoutine_003Ed__143 obj = new _003CPoseResumeRoutine_003Ed__143(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CResumeRoutine_003Ed__144))]
	private IEnumerator ResumeRoutine()
	{
		_003CResumeRoutine_003Ed__144 obj = new _003CResumeRoutine_003Ed__144(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	private void ShowTalkButton(string key, Action onClick)
	{
		if ((UnityEngine.Object)(object)talkButton == (UnityEngine.Object)null)
		{
			BuildTalkButton();
		}
		if ((UnityEngine.Object)(object)talkButton != (UnityEngine.Object)null)
		{
			talkKey = key;
			onTalkClicked = onClick;
			talkShown = true;
		}
	}

	private void HideTalkButton()
	{
		talkShown = false;
		onTalkClicked = null;
	}

	private void FadeTalkButton()
	{
		if (!((UnityEngine.Object)(object)talkGroup != (UnityEngine.Object)null))
		{
			return;
		}
		string text = ((!talkShown) ? null : talkKey);
		Button val;
		if (shownTalkKey != null && shownTalkKey != text)
		{
			float alpha = talkGroup.alpha;
			float deltaTime = Time.deltaTime;
			float num = deltaTime / 0.3f;
			float num2 = 0f - alpha;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj = num2 & 0;
			bool flag = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj);
			float alpha2 = 0f;
			if (!flag)
			{
				float num3 = 0f - alpha;
				float num4 = ((num3 < 0f) ? (-1f) : 1f);
				float num5 = num4 * num;
				alpha2 = num5 + alpha;
			}
			talkGroup.alpha = alpha2;
			float alpha3 = talkGroup.alpha;
			if (!(0f < alpha3))
			{
				shownTalkKey = null;
				float time = Time.time;
				talkHiddenAt = time;
			}
		}
		else if (text != null)
		{
			float time2 = Time.time;
			float num6 = time2 - talkHiddenAt;
			if (!(num6 < 0.35f))
			{
				if (shownTalkKey == null)
				{
					Font currentFont = LanguageManager.GetCurrentFont();
					bool flag2 = (UnityEngine.Object)(object)currentFont == (UnityEngine.Object)null;
					Font font = currentFont;
					if (flag2)
					{
						Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
						font = builtinResource;
					}
					talkLabel.font = font;
					string text2 = LanguageManager.GetText(text);
					talkLabel.text = text2;
					shownTalkKey = text;
				}
				float num7 = ((!(text == "talk_cut_button")) ? talkIdleAlpha : cutIdleAlpha);
				float num8 = ((!talkHovered) ? num7 : 1f);
				float alpha4 = talkGroup.alpha;
				float num9 = num7 - 0.001f;
				bool flag3 = !(num9 > alpha4);
				bool flag4 = false;
				if (!flag3)
				{
					bool flag5 = !talkHovered;
					flag4 = flag5;
				}
				float alpha5 = talkGroup.alpha;
				float deltaTime2 = Time.deltaTime;
				float num10 = ((!flag4) ? 0.12f : 0.3f);
				float num11 = deltaTime2 / num10;
				float num12 = num8 - alpha5;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
				object obj2 = num12 & 0;
				float alpha6;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num11) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2))
				{
					float num13 = num8 - alpha5;
					bool flag6 = !(num13 < 0f);
					float num14 = 1f;
					if (!flag6)
					{
						num14 = -1f;
					}
					float num15 = num14 * num11;
					alpha6 = num15 + alpha5;
				}
				else
				{
					alpha6 = num8;
				}
				talkGroup.alpha = alpha6;
				val = talkButton;
				goto IL_055b;
			}
		}
		val = talkButton;
		Selectable val2;
		bool interactable;
		if (text == null)
		{
			val2 = (Selectable)(object)talkButton;
			interactable = false;
			goto IL_042f;
		}
		goto IL_055b;
		IL_055b:
		interactable = shownTalkKey == text;
		val2 = (Selectable)(object)val;
		goto IL_042f;
		IL_042f:
		val2.interactable = interactable;
	}

	private unsafe void BuildTalkButton()
	{
		Object val = (UnityEngine.Object)(object)RageReaction.Instance;
		if (!((UnityEngine.Object)(object)RageReaction.Instance != (UnityEngine.Object)null))
		{
			goto IL_018d;
		}
		bool flag = RageReaction.Instance == null;
		Object val2 = null;
		nint num = unchecked((nint)null);
		Object val3 = (UnityEngine.Object)(object)RageReaction.Instance;
		Object val4;
		Transform val5;
		if (!flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
			if (!((UnityEngine.Object)(object)0 != (UnityEngine.Object)null))
			{
				goto IL_018d;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
			bool flag2 = (nint)0 == 0;
			val2 = null;
			num = unchecked((nint)null);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
			val3 = (UnityEngine.Object)(object)0;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
				Transform transform = ((Component)0).transform;
				bool flag3 = transform == null;
				val2 = null;
				num = unchecked((nint)null);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
				val3 = (UnityEngine.Object)(object)0;
				if (!flag3)
				{
					Transform parent = transform.parent;
					bool flag4 = parent == null;
					val4 = null;
					val5 = null;
					if (!flag4)
					{
						bool flag5 = (object)((object)parent).GetType() != typeof(RectTransform);
						Transform val6 = null;
						if (!flag5)
						{
							val6 = parent;
						}
						val4 = (UnityEngine.Object)(object)val6;
						val5 = null;
					}
					goto IL_019c;
				}
			}
		}
		goto IL_109e;
		IL_02fb:
		Graphic val7;
		val7.raycastTarget = true;
		Button component = ((Component)val4).GetComponent<Button>();
		talkButton = component;
		bool flag6 = (UnityEngine.Object)(object)talkButton == (UnityEngine.Object)null;
		bool flag7 = !flag6;
		val2 = null;
		Vector2 val9;
		Vector2 val8 = default;
		if (!flag7)
		{
			GameObject gameObject = ((Component)val4).gameObject;
			bool flag8 = gameObject == null;
			val8 = val9;
			val2 = null;
			num = unchecked((nint)null);
			val3 = val4;
			if (flag8)
			{
				goto IL_109e;
			}
			val2 = (UnityEngine.Object)(object)(talkButton = gameObject.AddComponent<Button>());
		}
		bool flag9 = talkButton == null;
		val8 = val9;
		num = unchecked((nint)null);
		val3 = (UnityEngine.Object)(object)talkButton;
		object obj6 = default;
		if (!flag9)
		{
			((Selectable)talkButton).transition = (Transition)0;
			bool flag10 = talkButton == null;
			val8 = val9;
			val2 = null;
			num = unchecked((nint)null);
			val3 = (UnityEngine.Object)(object)talkButton;
			if (!flag10)
			{
				((Selectable)talkButton).targetGraphic = val7;
				bool flag11 = talkButton == null;
				val8 = val9;
				val2 = (UnityEngine.Object)(object)val7;
				num = unchecked((nint)null);
				val3 = (UnityEngine.Object)(object)talkButton;
				if (!flag11)
				{
					((Selectable)talkButton).interactable = false;
					Button val10 = talkButton;
					bool flag12 = talkButton == null;
					val8 = val9;
					val2 = null;
					num = unchecked((nint)null);
					val3 = (UnityEngine.Object)(object)talkButton;
					if (!flag12)
					{
						UnityAction val11 = () =>
						{
							if (talkShown)
							{
								Action action = onTalkClicked;
								onTalkClicked = null;
								talkShown = false;
								talkGroup.alpha = 0f;
								shownTalkKey = null;
								float time = Time.time;
								talkHiddenAt = time;
								if (onTalkClicked != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v16.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
							}
						};
						bool flag13 = val10.m_OnClick == null;
						object obj = 0;
						val8 = val9;
						val2 = (UnityEngine.Object)(object)this;
						num = 0;
						val3 = (UnityEngine.Object)(object)val11;
						if (!flag13)
						{
							((UnityEvent)val10.m_OnClick).AddListener(val11);
							ButtonHoverScale component2 = ((Component)val4).GetComponent<ButtonHoverScale>();
							bool flag14 = (UnityEngine.Object)(object)component2 == (UnityEngine.Object)null;
							bool flag15 = !flag14;
							ButtonHoverScale buttonHoverScale = component2;
							val2 = null;
							val3 = (UnityEngine.Object)(object)component2;
							if (!flag15)
							{
								GameObject gameObject2 = ((Component)val4).gameObject;
								bool flag16 = gameObject2 == null;
								obj = 0;
								val8 = val9;
								val2 = null;
								num = unchecked((nint)null);
								val3 = val4;
								if (flag16)
								{
									goto IL_109e;
								}
								ButtonHoverScale buttonHoverScale2 = gameObject2.AddComponent<ButtonHoverScale>();
								buttonHoverScale = buttonHoverScale2;
								val2 = (UnityEngine.Object)(object)0;
								val3 = (UnityEngine.Object)(object)gameObject2;
							}
							bool flag17 = buttonHoverScale == null;
							obj = 0;
							val8 = val9;
							num = unchecked((nint)null);
							if (!flag17)
							{
								buttonHoverScale.selectable = (Selectable)(object)talkButton;
								buttonHoverScale.hoverScale = 1.05f;
								EventTrigger component3 = ((Component)val4).GetComponent<EventTrigger>();
								bool flag18 = (UnityEngine.Object)(object)component3 == (UnityEngine.Object)null;
								bool flag19 = !flag18;
								EventTrigger val12 = component3;
								if (!flag19)
								{
									GameObject gameObject3 = ((Component)val4).gameObject;
									bool flag20 = gameObject3 == null;
									obj = 0;
									val8 = val9;
									val2 = null;
									num = unchecked((nint)null);
									val3 = val4;
									if (flag20)
									{
										goto IL_109e;
									}
									EventTrigger val13 = gameObject3.AddComponent<EventTrigger>();
									val12 = val13;
								}
								Entry val14 = new Entry();
								bool flag21 = val14 == null;
								obj = 0;
								val8 = val9;
								val2 = null;
								num = unchecked((nint)null);
								val3 = (UnityEngine.Object)(object)val14;
								if (!flag21)
								{
									val14.eventID = (EventTriggerType)val5;
									UnityAction<BaseEventData> val15 = (BaseEventData _) =>
									{
										talkHovered = true;
									};
									bool flag22 = val14.callback == null;
									obj = 0;
									val8 = val9;
									val2 = (UnityEngine.Object)(object)this;
									num = 0;
									val3 = (UnityEngine.Object)(object)val15;
									if (!flag22)
									{
										((UnityEvent<BaseEventData>)(object)val14.callback).AddListener(val15);
										bool flag23 = val12 == null;
										obj = 0;
										val8 = val9;
										val2 = (UnityEngine.Object)(object)val15;
										num = 0;
										val3 = (UnityEngine.Object)(object)val14.callback;
										if (!flag23)
										{
											List<Entry> triggers = val12.triggers;
											bool flag24 = triggers == null;
											obj = 0;
											val8 = val9;
											val2 = null;
											num = 0;
											val3 = (UnityEngine.Object)(object)val12;
											if (!flag24)
											{
												triggers.Add(val14);
												Entry val16 = new Entry();
												bool flag25 = val16 == null;
												obj = 0;
												val8 = val9;
												val2 = null;
												num = 0;
												val3 = (UnityEngine.Object)(object)val16;
												if (!flag25)
												{
													val16.eventID = (EventTriggerType)1;
													UnityAction<BaseEventData> val17 = (BaseEventData _) =>
													{
														talkHovered = false;
													};
													bool flag26 = val16.callback == null;
													obj = 0;
													val8 = val9;
													val2 = (UnityEngine.Object)(object)this;
													num = 0;
													val3 = (UnityEngine.Object)(object)val17;
													if (!flag26)
													{
														((UnityEvent<BaseEventData>)(object)val16.callback).AddListener(val17);
														List<Entry> triggers2 = val12.triggers;
														bool flag27 = triggers2 == null;
														obj = 0;
														val8 = val9;
														val2 = null;
														num = 0;
														val3 = (UnityEngine.Object)(object)val12;
														if (!flag27)
														{
															triggers2.Add(val16);
															bool flag28 = RageReaction.Instance == null;
															obj = 0;
															val8 = val9;
															val2 = (UnityEngine.Object)(object)val16;
															num = 0;
															val3 = (UnityEngine.Object)(object)triggers2;
															if (!flag28)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
																Text val18 = (Text)(object)0;
																Type[] array = new Type[3];
																Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																bool flag29 = array == null;
																obj = 0;
																val8 = val9;
																val2 = null;
																num = 0;
																val3 = (UnityEngine.Object)(object)typeof(RectTransform);
																if (!flag29)
																{
																	if ((object)typeFromHandle != null)
																	{
																		nint num2 = (nint)array;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1410 @ rdx_v79 (Il2CppClass<System.Type[]>)+40]");
																		((List<Entry>)(object)typeFromHandle).Add((Entry)(object)0);
																		object obj2 = default;
																		bool flag30 = obj2 == null;
																		obj = 0;
																		val8 = val9;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1410 @ rdx_v79 (Il2CppClass<System.Type[]>)+40]");
																		val2 = (UnityEngine.Object)(object)0;
																		num = 0;
																		val3 = (UnityEngine.Object)(object)typeFromHandle;
																		if (flag30)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																			List<Entry> list = default;
																			throw list;
																		}
																	}
																	array[0] = typeFromHandle;
																	Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
																	if ((object)typeFromHandle2 != null)
																	{
																		nint num3 = (nint)array;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1438 @ rdx_v77 (Il2CppClass<System.Type[]>)+40]");
																		Entry val19 = (Entry)(object)0;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1438 @ rdx_v77 (Il2CppClass<System.Type[]>)+40]");
																		((List<Entry>)(object)typeFromHandle2).Add((Entry)(object)0);
																		object obj3 = default;
																		bool flag31 = obj3 == null;
																		obj = 0;
																		val8 = val9;
																		num = 0;
																		List<Entry> list2 = (List<Entry>)(object)typeFromHandle2;
																		if (flag31)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																			List<Entry> list3 = default;
																			throw list3;
																		}
																	}
																	array[1] = typeFromHandle2;
																	Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
																	if ((object)typeFromHandle3 != null)
																	{
																		nint num4 = (nint)array;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1466 @ rdx_v75 (Il2CppClass<System.Type[]>)+40]");
																		Entry val20 = (Entry)(object)0;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1466 @ rdx_v75 (Il2CppClass<System.Type[]>)+40]");
																		((List<Entry>)(object)typeFromHandle3).Add((Entry)(object)0);
																		object obj4 = default;
																		bool flag32 = obj4 == null;
																		obj = 0;
																		val8 = val9;
																		num = 0;
																		List<Entry> list4 = (List<Entry>)(object)typeFromHandle3;
																		if (flag32)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																			object obj5 = default;
																			throw obj5;
																		}
																	}
																	array[2] = typeFromHandle3;
																	GameObject val21 = new GameObject("TalkLabel", array);
																	bool flag33 = val21 == null;
																	obj = 0;
																	val8 = val9;
																	val2 = (UnityEngine.Object)(object)"TalkLabel";
																	num = (nint)array;
																	val3 = (UnityEngine.Object)(object)val21;
																	if (!flag33)
																	{
																		Transform transform2 = val21.transform;
																		bool flag34 = transform2 == null;
																		obj = 0;
																		val8 = val9;
																		val2 = (UnityEngine.Object)(object)typeof(RectTransform);
																		num = (nint)array;
																		val3 = (UnityEngine.Object)(object)val21;
																		if (!flag34)
																		{
																			if ((object)((object)transform2).GetType() == typeof(RectTransform))
																			{
																				val5 = transform2;
																			}
																			bool flag35 = val5 == null;
																			obj = 0;
																			val8 = val9;
																			nint num5 = (nint)typeof(RectTransform);
																			num = (nint)array;
																			if (flag35)
																			{
																				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																				throw new IndexOutOfRangeException();
																			}
																			val5.SetParent((Transform)(object)val4, false);
																			val5.SetAsLastSibling();
																			float num6 = default;
																			((RectTransform)val5).anchorMin = (Vector2)num6;
																			((RectTransform)val5).anchorMax = (Vector2)num6;
																			((RectTransform)val5).offsetMin = (Vector2)num6;
																			((RectTransform)val5).offsetMax = (Vector2)num6;
																			Text val22 = (talkLabel = val21.GetComponent<Text>());
																			bool flag36 = talkLabel == null;
																			float num7 = 20f;
																			obj = 0;
																			val8 = (Vector2)num6;
																			val2 = (UnityEngine.Object)(object)val22;
																			num = unchecked((nint)null);
																			val3 = (UnityEngine.Object)(object)talkLabel;
																			if (!flag36)
																			{
																				talkLabel.fontSize = 30;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
																				bool flag37 = (nint)0 == 0;
																				num7 = 20f;
																				obj = 0;
																				val8 = (Vector2)num6;
																				val2 = (UnityEngine.Object)(object)30;
																				num = unchecked((nint)null);
																				val3 = (UnityEngine.Object)(object)talkLabel;
																				if (!flag37)
																				{
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
																					FontStyle fontStyle = ((Text)0).fontStyle;
																					bool flag38 = talkLabel == null;
																					num7 = 20f;
																					obj = 0;
																					val8 = (Vector2)num6;
																					val2 = null;
																					num = unchecked((nint)null);
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
																					val3 = (UnityEngine.Object)(object)0;
																					if (!flag38)
																					{
																						talkLabel.fontStyle = fontStyle;
																						nint num8 = (nint)val18;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1598 @ r8_v36 (Il2CppClass<UnityEngine.UI.Text>)+2A0]");
																						num = 0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
																						Color color = ((Graphic)0).color;
																						val3 = (UnityEngine.Object)(object)talkLabel;
																						bool flag39 = talkLabel == null;
																						num7 = 20f;
																						obj = 0;
																						val8 = (Vector2)num6;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ r14_v1 (UnityEngine.Object)+38]");
																						val2 = (UnityEngine.Object)(object)0;
																						if (!flag39)
																						{
																							nint num9 = (nint)val3;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1601 @ r8_v38 (Il2CppClass<UnityEngine.Object>)+2B0]");
																							num = 0;
																							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1601 @ r8_v38 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
																							bool flag40 = talkLabel == null;
																							float num10 = num6;
																							num7 = num6;
																							obj = 0;
																							val8 = (Vector2)num6;
																							val2 = (UnityEngine.Object)(object)(&obj6);
																							val3 = (UnityEngine.Object)(object)talkLabel;
																							if (!flag40)
																							{
																								talkLabel.alignment = (TextAnchor)4;
																								val3 = (UnityEngine.Object)(object)talkLabel;
																								bool flag41 = talkLabel == null;
																								num10 = num6;
																								num7 = num6;
																								obj = 0;
																								val8 = (Vector2)num6;
																								val2 = (UnityEngine.Object)(object)4;
																								num = unchecked((nint)null);
																								if (!flag41)
																								{
																									nint num11 = (nint)val3;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1634 @ r8_v41 (Il2CppClass<UnityEngine.Object>)+2D0]");
																									num = 0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1634 @ r8_v41 (Il2CppClass<UnityEngine.Object>)+2C8] (should have been resolved before IL gen)");
																									CanvasGroup val23 = (talkGroup = val21.GetComponent<CanvasGroup>());
																									bool flag42 = talkGroup == null;
																									num10 = num6;
																									num7 = num6;
																									obj = 0;
																									val8 = (Vector2)num6;
																									val2 = (UnityEngine.Object)(object)val23;
																									val3 = (UnityEngine.Object)(object)talkGroup;
																									if (!flag42)
																									{
																										talkGroup.alpha = 0f;
																										bool flag43 = talkGroup == null;
																										num10 = num6;
																										num7 = 0f;
																										obj = 0;
																										val8 = (Vector2)num6;
																										val2 = (UnityEngine.Object)(object)val23;
																										num = unchecked((nint)null);
																										val3 = (UnityEngine.Object)(object)talkGroup;
																										if (!flag43)
																										{
																											talkGroup.blocksRaycasts = false;
																											return;
																										}
																									}
																								}
																							}
																						}
																					}
																				}
																			}
																		}
																	}
																}
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_109e;
		IL_109e:
		throw new NullReferenceException();
		IL_018d:
		val4 = null;
		val5 = null;
		goto IL_019c;
		IL_019c:
		if (!(val4 != (UnityEngine.Object)null))
		{
			return;
		}
		bool flag44 = val4 == null;
		val2 = null;
		num = unchecked((nint)null);
		val3 = val4;
		if (!flag44)
		{
			Graphic component4 = ((Component)val4).GetComponent<Graphic>();
			if ((UnityEngine.Object)(object)component4 == (UnityEngine.Object)null)
			{
				GameObject gameObject4 = ((Component)val4).gameObject;
				bool flag45 = gameObject4 == null;
				val2 = null;
				num = unchecked((nint)null);
				val3 = val4;
				if (!flag45)
				{
					Image val24 = gameObject4.AddComponent<Image>();
					bool flag46 = val24 == null;
					val2 = (UnityEngine.Object)(object)0;
					num = unchecked((nint)null);
					val3 = (UnityEngine.Object)(object)gameObject4;
					if (!flag46)
					{
						((Graphic)val24).color = obj6;
						val9 = (Vector2)0;
						val7 = (Graphic)(object)val24;
						goto IL_02fb;
					}
				}
			}
			else
			{
				bool flag47 = component4 == null;
				val9 = val8;
				val7 = component4;
				val2 = null;
				num = unchecked((nint)null);
				val3 = (UnityEngine.Object)(object)component4;
				if (!flag47)
				{
					goto IL_02fb;
				}
			}
		}
		goto IL_109e;
	}

	private void Cancel()
	{
		active = false;
		poseOrder = false;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F83]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		nextOrderKind = "first";
		ignoreStreak = 0;
		repeatOrder = null;
		_003CMemoOutRoutine_003Ed__176 obj = new _003CMemoOutRoutine_003Ed__176(0);
		obj._003C_003E4__this = this;
		obj.obeyed = false;
		Coroutine val = ((MonoBehaviour)this).StartCoroutine((IEnumerator)obj);
	}

	private static string PoseGroup(string posePath)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F9A]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		if (posePath != null)
		{
			bool flag = posePath.StartsWith("2-");
			bool flag2 = !flag;
			string result = posePath;
			if (!flag2)
			{
				result = "2";
			}
			return result;
		}
		return (string)(object)new NullReferenceException();
	}

	private unsafe bool Generate()
	{
		_003C_003Ec__DisplayClass151_0 CS__003C_003E8__locals10 = new _003C_003Ec__DisplayClass151_0();
		BodyPoseController bodyPoseController = BodyPose;
		bool flag = bodyPoseController == null;
		BodyPoseController bodyPoseController2 = null;
		string text;
		float num7;
		if (!flag)
		{
			string currentPosePath = bodyPoseController.CurrentPosePath;
			bool flag2 = CS__003C_003E8__locals10 == null;
			bodyPoseController2 = bodyPoseController;
			if (!flag2)
			{
				CS__003C_003E8__locals10.current = currentPosePath;
				bodyPoseController2 = (BodyPoseController)(CS__003C_003E8__locals10 + 16);
				text = CS__003C_003E8__locals10.current;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F9A]");
				if ((nint)0 == 0)
				{
					_ = 1;
					bodyPoseController2 = (BodyPoseController)(object)"2-";
				}
				if (text != null)
				{
					if (text.StartsWith("2-"))
					{
						text = "2";
					}
					poseOrder = false;
					if (fixedOrder == null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6F7C]");
						if ((nint)0 == 0)
						{
							_ = 1;
						}
						if (trackedPose != null && trackedPose != "3")
						{
							nint num = (nint)typeof(MassageStateManager);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v844 @ rax_v95 (Il2CppClass<MassageStateManager>)+B8]");
							nint num2 = 0;
							MassageStateManager massageStateManager = MassageStateManager.Instance;
							bool flag3 = MassageStateManager.Instance == null;
							bodyPoseController2 = (BodyPoseController)num2;
							if (!flag3)
							{
								bodyPoseController2 = (BodyPoseController)(object)massageStateManager._003CState_003Ek__BackingField;
								if (massageStateManager._003CState_003Ek__BackingField != null)
								{
									float num3 = poseEnterTime - (float)((MonoBehaviour)bodyPoseController2).m_CancellationTokenSource;
									float num4 = num3 * 60f;
									float num5 = poseBudget * 60f;
									float num6 = num5 - 0.5f;
									bool flag4 = num4 < num6;
									num7 = 0.5f;
									if (flag4)
									{
										goto IL_0983;
									}
									ClearEntries();
									Entry entry = new Entry();
									if (entry != null)
									{
										entry.part = "pose";
										bodyPoseController2 = (BodyPoseController)(entry + 16);
										entry.wanted = 1;
										if (entries != null)
										{
											entries.Add(entry);
											BuildEntries();
											requestPose = text;
											poseOrder = true;
											goto IL_0a45;
										}
									}
								}
							}
							goto IL_0858;
						}
					}
					num7 = 0.5f;
					goto IL_0983;
				}
			}
		}
		goto IL_0858;
		IL_09d3:
		BuildEntries();
		requestPose = text;
		goto IL_0a45;
		IL_0983:
		string text2 = default;
		if (fixedOrder != null)
		{
			fixedOrder = null;
			List<string> parts = MassageActionTable.GetParts(CS__003C_003E8__locals10.current);
			CS__003C_003E8__locals10.parts = parts;
			Predicate<(string, int)> match = ((string part, int count) o) =>
			{
				if (CS__003C_003E8__locals10.parts == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				bool flag9 = ((List<object>)(object)CS__003C_003E8__locals10.parts).Contains((object)o);
				return (!flag9) ? flag9 : HasUnlockedAction(CS__003C_003E8__locals10.current, (string)o);
			};
			if (fixedOrder.TrueForAll(match))
			{
				ClearEntries();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
				List<(string, int)>.Enumerator enumerator = default;
				while (enumerator.MoveNext())
				{
					List<object> list = (List<object>)(object)entries;
					Entry entry2 = new Entry();
					bool flag5 = entry2 == null;
					bodyPoseController2 = (BodyPoseController)(object)entry2;
					if (!flag5)
					{
						entry2.part = text2;
						bodyPoseController2 = (BodyPoseController)(entry2 + 16);
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
						entry2.wanted = (int)text2;
						if (entries != null)
						{
							int version = list._version + 1;
							list._version = version;
							bodyPoseController2 = (BodyPoseController)(object)list._items;
							if (list._items != null)
							{
								if (list._size >= (nint)((MonoBehaviour)bodyPoseController2).m_CancellationTokenSource)
								{
									((List<object>)(object)entries).AddWithResize((object)entry2);
									continue;
								}
								int size = list._size + 1;
								list._size = size;
								if (list._size < (nint)((MonoBehaviour)bodyPoseController2).m_CancellationTokenSource)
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
				enumerator.Dispose();
				goto IL_09d3;
			}
		}
		List<string> list3;
		string item;
		if (text == "2")
		{
			List<string> list2 = new List<string>();
			bool flag6 = list2 == null;
			bodyPoseController2 = (BodyPoseController)(object)list2;
			if (flag6)
			{
				goto IL_0858;
			}
			list2.Add("2-1");
			list3 = list2;
			item = "2-2";
		}
		else
		{
			List<string> list4 = new List<string>();
			bool flag7 = list4 == null;
			bodyPoseController2 = (BodyPoseController)(object)list4;
			if (flag7)
			{
				goto IL_0858;
			}
			item = CS__003C_003E8__locals10.current;
			list3 = list4;
		}
		list3.Add(item);
		if (repeatOrder != null)
		{
			repeatOrder = null;
			if (CanRepeat(repeatOrder, list3))
			{
				ClearEntries();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
				List<(string, int)>.Enumerator enumerator2 = default;
				while (enumerator2.MoveNext())
				{
					List<object> list5 = (List<object>)(object)entries;
					Entry entry3 = new Entry();
					bool flag8 = entry3 == null;
					bodyPoseController2 = (BodyPoseController)(object)entry3;
					if (!flag8)
					{
						entry3.part = text2;
						bodyPoseController2 = (BodyPoseController)(entry3 + 16);
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm6,8\"");
						entry3.wanted = (int)text2;
						if (entries != null)
						{
							int version2 = list5._version + 1;
							list5._version = version2;
							bodyPoseController2 = (BodyPoseController)(object)list5._items;
							if (list5._items != null)
							{
								if (list5._size >= (nint)((MonoBehaviour)bodyPoseController2).m_CancellationTokenSource)
								{
									((List<object>)(object)entries).AddWithResize((object)entry3);
									continue;
								}
								int size2 = list5._size + 1;
								list5._size = size2;
								if (list5._size < (nint)((MonoBehaviour)bodyPoseController2).m_CancellationTokenSource)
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
				enumerator2.Dispose();
				goto IL_09d3;
			}
			if (list3 == null)
			{
				goto IL_0858;
			}
		}
		if (list3._size == 2)
		{
			float value = Random.value;
			if (num7 > value)
			{
				((List<object>)(object)list3).Reverse();
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator3 = default;
		do
		{
			if (!enumerator3.MoveNext())
			{
				((List<string>.Enumerator*)(&enumerator3))->Dispose();
				return false;
			}
		}
		while (!Generate(text2));
		requestPose = text;
		((List<string>.Enumerator*)(&enumerator3))->Dispose();
		goto IL_0a45;
		IL_0858:
		throw new NullReferenceException();
		IL_0a45:
		return true;
	}

	private unsafe bool Generate(string pose)
	{
		Dictionary<string, MassageActionInfo> dictionary = new Dictionary<string, MassageActionInfo>();
		List<string> parts = MassageActionTable.GetParts(pose);
		bool flag = parts == null;
		string text = pose;
		if (!flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			PartCondition partCondition = default;
			string text2 = default;
			while (enumerator.MoveNext())
			{
				if ((UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null)
				{
					((Dictionary<string, MassageActionInfo>)null)[(string)null] = null;
					bool flag2 = partCondition == null;
					text = null;
					if (flag2)
					{
						throw new NullReferenceException();
					}
					if (partCondition.IsInPain(text2))
					{
						continue;
					}
				}
				MassageActionInfo massageActionInfo = MildestUnlocked(pose, text2);
				if (massageActionInfo != null)
				{
					bool flag3 = dictionary == null;
					text = pose;
					if (flag3)
					{
						throw new NullReferenceException();
					}
					((Dictionary<object, object>)(object)dictionary)[(object)text2] = massageActionInfo;
				}
			}
			((List<string>.Enumerator*)(&enumerator))->Dispose();
			nint num = (nint)typeof(ActionOrderManager);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v778 @ rax_v29 (Il2CppClass<ActionOrderManager>)+B8]");
			nint num2 = 0;
			ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
			bool flag4 = ActionOrderManager.Instance == null;
			text = (string)num2;
			if (!flag4)
			{
				float num3 = actionOrderManager.actionCostSeconds / 60f;
				nint num4 = (nint)typeof(MassageStateManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v936 @ rax_v32 (Il2CppClass<MassageStateManager>)+B8]");
				nint num5 = 0;
				MassageStateManager massageStateManager = MassageStateManager.Instance;
				bool flag5 = MassageStateManager.Instance == null;
				text = (string)num5;
				if (!flag5)
				{
					text = (string)(object)massageStateManager._003CState_003Ek__BackingField;
					if (massageStateManager._003CState_003Ek__BackingField != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v717 @ rcx_v10 (System.String)+18]");
						float num6 = 0f / num3;
						float num7 = num6 + 0.001f;
						if (!(6f > num7))
						{
							float num8 = 6f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1056 @ stack_8 (System.Object)+24]");
							float num9 = num8 / 0f;
							double num10 = Math.Ceiling(num9);
							bool flag6 = dictionary == null;
							text = (string)(object)typeof(Math);
							if (flag6)
							{
								goto IL_078c;
							}
							int count = dictionary.Count;
							if (!((double)count < num10))
							{
								int num11 = 0;
								PartCondition partCondition2 = default;
								string text3 = default;
								object CS__003C_003E8__locals14 = default;
								List<object>.Enumerator enumerator3 = default;
								MassageState state = default;
								while (num11 < 12)
								{
									_003C_003Ec__DisplayClass152_0 CS__003C_003E8__locals12 = new _003C_003Ec__DisplayClass152_0();
									Dictionary<string, MassageActionInfo>.KeyCollection keys = dictionary.Keys;
									List<string> list = (List<string>)(object)new List<object>(keys);
									Dictionary<string, float> order = new Dictionary<string, float>();
									int num15;
									List<Entry> list2;
									if (CS__003C_003E8__locals12 != null)
									{
										CS__003C_003E8__locals12.order = order;
										text = (string)(CS__003C_003E8__locals12 + 16);
										if (list != null)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
											while (enumerator.MoveNext())
											{
												bool flag7 = ((List<string>.Enumerator*)null)->MoveNext();
												Dictionary<string, float> dictionary2;
												Dictionary<object, float> dictionary3;
												if (!((UnityEngine.Object)(object)flag7 != (UnityEngine.Object)null))
												{
													dictionary2 = CS__003C_003E8__locals12.order;
												}
												else
												{
													((Dictionary<string, MassageActionInfo>)null)[(string)null] = null;
													bool flag8 = partCondition2 == null;
													text = null;
													if (flag8)
													{
														throw new NullReferenceException();
													}
													bool flag9 = partCondition2.IsStiff(text3);
													dictionary2 = CS__003C_003E8__locals12.order;
													if (flag9)
													{
														num9 = 0f;
														dictionary3 = (Dictionary<object, float>)(object)CS__003C_003E8__locals12.order;
														goto IL_08bc;
													}
												}
												num9 = 1f;
												dictionary3 = (Dictionary<object, float>)(object)dictionary2;
												goto IL_08bc;
												IL_08bc:
												float value = Random.value;
												bool flag10 = dictionary3 == null;
												text = null;
												if (!flag10)
												{
													float num12 = value * 0.9f;
													List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(num12 + num9);
													dictionary3[text3] = (float)enumerator2;
													continue;
												}
												throw new NullReferenceException();
											}
											((List<string>.Enumerator*)(&enumerator))->Dispose();
											Comparison<string> comparison = (Comparison<object>)((string x, string y) =>
											{
												if (CS__003C_003E8__locals12.order != null)
												{
													float num19 = ((Dictionary<object, float>)(object)CS__003C_003E8__locals12.order)[(object)x];
													if (CS__003C_003E8__locals12.order != null)
													{
														float value2 = ((Dictionary<object, float>)(object)CS__003C_003E8__locals12.order)[(object)y];
														float num20 = default;
														return num20.CompareTo(value2);
													}
												}
												NullReferenceException ex = new NullReferenceException();
												return (int)ex;
											});
											((List<object>)(object)list).Sort((Comparison<object>)comparison);
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1056 @ stack_8 (System.Object)+20]");
											bool flag11 = !(0.0 > num10);
											double num13 = num10;
											if (!flag11)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1056 @ stack_8 (System.Object)+20]");
												num13 = 0.0;
											}
											if (!(num13 < (double)list._size))
											{
												num13 = list._size;
											}
											int num14 = (int)(num13 + 1);
											num15 = Random.Range((int)num10, num14);
											list2 = new List<Entry>();
											bool flag12 = num15 <= 0;
											int num16 = 0;
											if (flag12)
											{
												goto IL_0525;
											}
											while (true)
											{
												Entry entry = new Entry();
												string part = list[num16];
												if (entry == null)
												{
													break;
												}
												entry.part = part;
												text = (string)(entry + 16);
												entry.wanted = 1;
												if (list2 == null)
												{
													break;
												}
												list2.Add(entry);
												num16++;
												if (num16 < num15)
												{
													continue;
												}
												goto IL_0525;
											}
										}
									}
									goto IL_078c;
									IL_0525:
									object obj = 6 - num15;
									if ((nint)obj <= 0)
									{
										goto IL_0618;
									}
									while (true)
									{
										Predicate<Entry> match = (Predicate<object>)((Entry e) =>
										{
											if (e == null)
											{
												NullReferenceException ex = new NullReferenceException();
												return (byte)(int)ex != 0;
											}
											object obj2 = e.wanted - ((ArinRequest)CS__003C_003E8__locals14).countPerPartMax;
											int num19 = e.wanted ^ ((ArinRequest)CS__003C_003E8__locals14).countPerPartMax;
											int num20 = e.wanted ^ obj2;
											int num21 = num19 & num20;
											bool flag14 = num21 < 0;
											bool flag15 = (nint)obj2 < 0;
											return flag15 != flag14;
										});
										if (list2 == null)
										{
											break;
										}
										List<object> list3 = ((List<object>)(object)list2).FindAll((Predicate<object>)match);
										if (list3 == null)
										{
											break;
										}
										int index = Random.Range(0, list3._size);
										Entry entry2 = ((List<Entry>)(object)list3)[index];
										if (entry2 == null)
										{
											break;
										}
										int wanted = entry2.wanted + 1;
										entry2.wanted = wanted;
										obj--;
										if ((nint)obj > 0)
										{
											continue;
										}
										goto IL_0618;
									}
									goto IL_078c;
									IL_0618:
									List<MassageActionInfo> list4 = new List<MassageActionInfo>();
									if (list2 != null)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
										while (enumerator3.MoveNext())
										{
											bool flag13 = text3 == null;
											int num17 = 0;
											Dictionary<object, object> dictionary4 = (Dictionary<object, object>)(&enumerator3);
											if (!flag13)
											{
												while (true)
												{
													int num18 = num17;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1262 @ stack_-98 (System.String)+18]");
													if ((nint)num18 >= (nint)0)
													{
														break;
													}
													object item = ((Dictionary<object, object>)(object)dictionary)[(object)text3._stringLength];
													if (list4 != null)
													{
														list4.Add((MassageActionInfo)item);
														num17++;
														continue;
													}
													throw new NullReferenceException();
												}
												continue;
											}
											throw new NullReferenceException();
										}
										((List<Entry>.Enumerator*)(&enumerator3))->Dispose();
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180512670");
										float percent = MassageRejection.GetPercent(list4, state);
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1056 @ stack_8 (System.Object)+28]");
										if (percent > 0f)
										{
											num11++;
											continue;
										}
										((ArinRequest)CS__003C_003E8__locals14).ClearEntries();
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1056 @ stack_8 (System.Object)+B0]");
										if ((nint)0 != 0)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1056 @ stack_8 (System.Object)+B0]");
											((List<object>)0).AddRange(list2);
											((ArinRequest)CS__003C_003E8__locals14).BuildEntries();
											return true;
										}
									}
									goto IL_078c;
								}
							}
						}
						return false;
					}
				}
			}
		}
		goto IL_078c;
		IL_078c:
		throw new NullReferenceException();
	}

	private unsafe static bool CanRepeat(List<(string part, int count)> order, List<string> poses)
	{
		nint num = (nint)typeof(ActionOrderManager);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v55 @ rax_v3 (Il2CppClass<ActionOrderManager>)+B8]");
		nint num2 = 0;
		ActionOrderManager actionOrderManager = ActionOrderManager.Instance;
		if (ActionOrderManager.Instance != null)
		{
			float num3 = actionOrderManager.actionCostSeconds / 60f;
			nint num4 = (nint)typeof(MassageStateManager);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rax_v13 (Il2CppClass<MassageStateManager>)+B8]");
			nint num5 = 0;
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			bool flag = MassageStateManager.Instance == null;
			num2 = num5;
			if (!flag)
			{
				num2 = (nint)massageStateManager._003CState_003Ek__BackingField;
				if (massageStateManager._003CState_003Ek__BackingField != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v90 @ rcx_v6 (Il2CppStaticFields<ActionOrderManager>)+18]");
					float num6 = 0f / num3;
					float num7 = num6 + 0.001f;
					if (!(6f > num7))
					{
						if (poses == null)
						{
							goto IL_01b0;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						List<object>.Enumerator enumerator = default;
						string pose = default;
						while (enumerator.MoveNext())
						{
							_003C_003Ec__DisplayClass153_0 CS__003C_003E8__locals7 = new _003C_003Ec__DisplayClass153_0();
							if (CS__003C_003E8__locals7 != null)
							{
								CS__003C_003E8__locals7.pose = pose;
								List<string> parts = MassageActionTable.GetParts(CS__003C_003E8__locals7.pose);
								CS__003C_003E8__locals7.parts = parts;
								Predicate<(string, int)> match = ((string part, int count) o) =>
								{
									if (CS__003C_003E8__locals7.parts != null)
									{
										if (((List<object>)(object)CS__003C_003E8__locals7.parts).Contains((object)o))
										{
											if ((UnityEngine.Object)(object)PartCondition.Instance != (UnityEngine.Object)null)
											{
												if (PartCondition.Instance == null)
												{
													goto IL_00b0;
												}
												if (PartCondition.Instance.IsInPain((string)o))
												{
													goto IL_00aa;
												}
											}
											MassageActionInfo massageActionInfo = MildestUnlocked(CS__003C_003E8__locals7.pose, (string)o);
											bool flag2 = massageActionInfo == null;
											return !flag2;
										}
										goto IL_00aa;
									}
									goto IL_00b0;
									IL_00aa:
									return false;
									IL_00b0:
									NullReferenceException ex = new NullReferenceException();
									return (byte)(int)ex != 0;
								};
								if (order != null)
								{
									if (order.TrueForAll(match))
									{
										((ValueType)(&enumerator))..ctor();
										return true;
									}
									continue;
								}
								throw new NullReferenceException();
							}
							throw new NullReferenceException();
						}
						((List<string>.Enumerator*)(&enumerator))->Dispose();
					}
					return false;
				}
			}
		}
		goto IL_01b0;
		IL_01b0:
		throw new NullReferenceException();
	}

	private unsafe static MassageActionInfo MildestUnlocked(string pose, string part)
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if (MassageStateManager.Instance != null && massageStateManager._003CState_003Ek__BackingField != null)
		{
			int unlockedLevel = massageStateManager._003CState_003Ek__BackingField.GetUnlockedLevel(part);
			List<MassageActionInfo> actions = MassageActionTable.GetActions(pose, part);
			if (actions != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				MassageActionInfo massageActionInfo = null;
				List<object>.Enumerator enumerator = default;
				MassageActionInfo massageActionInfo2 = default;
				while (true)
				{
					if (enumerator.MoveNext())
					{
						bool flag = massageActionInfo2 == null;
						List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
						if (!flag)
						{
							if (massageActionInfo2.number > unlockedLevel || massageActionInfo2.DemoLocked)
							{
								continue;
							}
							if (massageActionInfo != null)
							{
								if (massageActionInfo2 == null)
								{
									break;
								}
								if (massageActionInfo2.level >= massageActionInfo.level)
								{
									continue;
								}
							}
							massageActionInfo = massageActionInfo2;
							continue;
						}
						throw new NullReferenceException();
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
					return massageActionInfo;
				}
				throw new NullReferenceException();
			}
		}
		throw new NullReferenceException();
	}

	private static bool HasUnlockedAction(string pose, string part)
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		if (MassageStateManager.Instance != null && massageStateManager._003CState_003Ek__BackingField != null)
		{
			int unlockedLevel = massageStateManager._003CState_003Ek__BackingField.GetUnlockedLevel(part);
			List<MassageActionInfo> actions = MassageActionTable.GetActions(pose, part);
			if (actions != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				MassageActionInfo massageActionInfo = default;
				while (true)
				{
					if (enumerator.MoveNext())
					{
						if (massageActionInfo == null)
						{
							break;
						}
						if (massageActionInfo.number <= unlockedLevel && !massageActionInfo.DemoLocked)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
							return true;
						}
						continue;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
					return false;
				}
				throw new NullReferenceException();
			}
		}
		throw new NullReferenceException();
	}

	private string RequestList()
	{
		Converter<object, object> converter = (Converter<object, object>)_003C_003Ec._003C_003E9__156_0;
		if (_003C_003Ec._003C_003E9__156_0 == null)
		{
			converter = (Converter<object, object>)(_003C_003Ec._003C_003E9__156_0 = (Entry e) =>
			{
				if (e != null)
				{
					string key = "part_" + e.part;
					return LanguageManager.GetText(key);
				}
				return (string)(object)new NullReferenceException();
			});
		}
		if (entries != null)
		{
			List<object> list = ((List<object>)(object)entries).ConvertAll(converter);
			if (list != null)
			{
				if (list._size > 1)
				{
					int index = list._size - 1;
					string text = ((List<string>)(object)list)[index];
					int index2 = list._size - 1;
					((List<string>)(object)list).RemoveAt(index2);
					string text2 = LanguageManager.GetText("list_separator");
					string text3 = string.Join(text2, (IEnumerable<string>)list);
					string text4 = LanguageManager.GetText("list_last_separator");
					return text3 + text4 + text;
				}
				if (list._size == 1)
				{
					return ((List<string>)(object)list)[0];
				}
				return "";
			}
		}
		return (string)(object)new NullReferenceException();
	}

	private static string RouteLine(string prefix)
	{
		string text = RouteKey(prefix);
		if (text == null)
		{
			return "";
		}
		return LanguageManager.GetText(text);
	}

	private static string RouteKey(string prefix)
	{
		DataManager instance = DataManager.instance;
		string text2;
		if (DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				string text;
				if (nowPlayer.smChoice == 1)
				{
					text = "_s";
				}
				else
				{
					if (nowPlayer.smChoice != 2)
					{
						goto IL_00dd;
					}
					text = "_m";
				}
				if (text != null)
				{
					string prefix2 = prefix + text;
					text2 = RandomKey(prefix2);
					if (text2 != null)
					{
						goto IL_00ef;
					}
				}
				goto IL_00dd;
			}
		}
		return (string)(object)new NullReferenceException();
		IL_00ef:
		return text2;
		IL_00dd:
		text2 = RandomKey(prefix);
		goto IL_00ef;
	}

	public static string RandomLine(string prefix)
	{
		string text = RandomKey(prefix);
		if (text == null)
		{
			return "";
		}
		return LanguageManager.GetText(text);
	}

	private static string RandomKey(string prefix)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6FA4]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		object obj = 0;
		object arg = default;
		while (true)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string text = $"{prefix}_{arg}";
			string text2 = LanguageManager.GetText(text);
			if (!(text2 != text))
			{
				break;
			}
			obj++;
			object obj2 = 1;
		}
		if (obj == null)
		{
			return null;
		}
		int num = obj + 1;
		int num2 = Random.Range(1, num);
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg2 = default;
		return $"{prefix}_{arg2}";
	}

	private static bool HasText(string key)
	{
		string text = LanguageManager.GetText(key);
		return text != key;
	}

	private unsafe void HandleSelectionChanged()
	{
		if (!active || inCombo || !((UnityEngine.Object)(object)ActionOrderManager.Instance != (UnityEngine.Object)null))
		{
			return;
		}
		List<string> selectedParts = ActionOrderManager.Instance.GetSelectedParts();
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		Entry entry = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				_003C_003Ec__DisplayClass165_0 CS__003C_003E8__locals6 = new _003C_003Ec__DisplayClass165_0();
				if (CS__003C_003E8__locals6 != null)
				{
					CS__003C_003E8__locals6.entry = entry;
					Entry entry2 = CS__003C_003E8__locals6.entry;
					Predicate<string> match = (Predicate<object>)((string p) =>
					{
						Entry entry3 = CS__003C_003E8__locals6.entry;
						if (CS__003C_003E8__locals6.entry == null)
						{
							NullReferenceException ex = new NullReferenceException();
							return (byte)(int)ex != 0;
						}
						return p == entry3.part;
					});
					if (selectedParts != null)
					{
						List<object> list = ((List<object>)(object)selectedParts).FindAll((Predicate<object>)match);
						if (list != null)
						{
							if (CS__003C_003E8__locals6.entry == null)
							{
								break;
							}
							entry2.shown = list._size;
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<Entry>.Enumerator*)(&enumerator))->Dispose();
			RefreshMemo();
			return;
		}
		throw new NullReferenceException();
	}

	private void BuildMemo()
	{
		Object val3;
		Object val2;
		Object val;
		Type[] array;
		if ((UnityEngine.Object)(object)ActionOrderManager.Instance != (UnityEngine.Object)null)
		{
			bool flag = ActionOrderManager.Instance == null;
			val = null;
			array = null;
			val2 = (UnityEngine.Object)(object)ActionOrderManager.Instance;
			if (flag)
			{
				goto IL_0f80;
			}
			Canvas componentInParent = ((Component)ActionOrderManager.Instance).GetComponentInParent<Canvas>(true);
			val3 = (UnityEngine.Object)(object)componentInParent;
		}
		else
		{
			val3 = null;
		}
		bool flag2 = val3 == (UnityEngine.Object)null;
		bool flag3 = !flag2;
		Canvas val4 = (Canvas)(object)val3;
		if (!flag3)
		{
			Canvas val5 = Letterbox16x9.MainCanvas();
			val4 = val5;
		}
		if (!((UnityEngine.Object)(object)val4 != (UnityEngine.Object)null))
		{
			return;
		}
		bool flag4 = val4 == null;
		val = null;
		array = null;
		val2 = (UnityEngine.Object)(object)val4;
		Transform val6;
		Type[] array2;
		GameObject val7;
		int num6;
		if (!flag4)
		{
			Canvas rootCanvas = val4.rootCanvas;
			bool flag5 = rootCanvas == null;
			val = null;
			array = null;
			val2 = (UnityEngine.Object)(object)val4;
			if (!flag5)
			{
				Transform transform = ((Component)rootCanvas).transform;
				val6 = Letterbox16x9.ContentRoot(transform);
				array2 = new Type[5];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag6 = array2 == null;
				val = null;
				array = null;
				val2 = (UnityEngine.Object)(object)typeof(RectTransform);
				if (!flag6)
				{
					if ((object)typeFromHandle != null)
					{
						nint num = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1057 @ rdx_v117 (Il2CppClass<System.Type[]>)+40]");
						val = (UnityEngine.Object)(object)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj = default;
						bool flag7 = obj == null;
						array = null;
						val2 = (UnityEngine.Object)(object)typeFromHandle;
						if (flag7)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type = default;
							throw type;
						}
					}
					array2[0] = typeFromHandle;
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
					if ((object)typeFromHandle2 != null)
					{
						nint num2 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1279 @ rdx_v115 (Il2CppClass<System.Type[]>)+40]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj3 = default;
						bool flag8 = obj3 == null;
						array = null;
						Type type2 = typeFromHandle2;
						if (flag8)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type3 = default;
							throw type3;
						}
					}
					array2[1] = typeFromHandle2;
					Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
					if ((object)typeFromHandle3 != null)
					{
						nint num3 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1406 @ rdx_v113 (Il2CppClass<System.Type[]>)+40]");
						object obj4 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj5 = default;
						bool flag9 = obj5 == null;
						array = null;
						Type type4 = typeFromHandle3;
						if (flag9)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type5 = default;
							throw type5;
						}
					}
					array2[2] = typeFromHandle3;
					Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(HorizontalLayoutGroup));
					if ((object)typeFromHandle4 != null)
					{
						nint num4 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1488 @ rdx_v111 (Il2CppClass<System.Type[]>)+40]");
						object obj6 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj7 = default;
						bool flag10 = obj7 == null;
						array = null;
						Type type6 = typeFromHandle4;
						if (flag10)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type7 = default;
							throw type7;
						}
					}
					array2[3] = typeFromHandle4;
					Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(ContentSizeFitter));
					if ((object)typeFromHandle5 != null)
					{
						nint num5 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1531 @ rdx_v109 (Il2CppClass<System.Type[]>)+40]");
						object obj8 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj9 = default;
						bool flag11 = obj9 == null;
						array = null;
						Type type8 = typeFromHandle5;
						if (flag11)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type9 = default;
							throw type9;
						}
					}
					array2[4] = typeFromHandle5;
					val7 = new GameObject("ArinRequestMemo", array2);
					bool flag12 = val7 == null;
					num6 = 0;
					val = (UnityEngine.Object)(object)"ArinRequestMemo";
					array = array2;
					val2 = (UnityEngine.Object)(object)val7;
					if (!flag12)
					{
						Transform transform2 = val7.transform;
						if (transform2 == null)
						{
							memo = (RectTransform)(object)transform2;
							val = null;
							goto IL_0583;
						}
						bool flag13 = (object)((object)transform2).GetType() != typeof(RectTransform);
						Transform val8 = null;
						if (!flag13)
						{
							val8 = transform2;
						}
						bool flag14 = val8 == null;
						num6 = 0;
						nint num7 = (nint)typeof(RectTransform);
						array = array2;
						if (!flag14)
						{
							memo = (RectTransform)(object)val8;
							bool flag15 = (object)((object)transform2).GetType() != typeof(RectTransform);
							val = null;
							if (!flag15)
							{
								val = (UnityEngine.Object)(object)transform2;
							}
							bool flag16 = val == null;
							num6 = 0;
							array = array2;
							nint num8 = (nint)typeof(RectTransform);
							if (!flag16)
							{
								goto IL_0583;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							num7 = num8;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						throw new IndexOutOfRangeException();
					}
				}
			}
		}
		goto IL_0f80;
		IL_06f6:
		bool flag17 = memo == null;
		num6 = 0;
		val2 = (UnityEngine.Object)(object)memo;
		if (!flag17)
		{
			Vector2 val9 = default;
			memo.anchorMax = val9;
			memo.anchorMin = val9;
			bool flag18 = memo == null;
			num6 = 0;
			val = (UnityEngine.Object)val9;
			array = null;
			val2 = (UnityEngine.Object)(object)memo;
			if (!flag18)
			{
				memo.pivot = val9;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ArinRequest)+54]");
				float num9 = 0f;
				bool flag19 = memo == null;
				Vector2 val10 = val9;
				num6 = 0;
				val = (UnityEngine.Object)val9;
				array = null;
				val2 = (UnityEngine.Object)(object)memo;
				if (!flag19)
				{
					memo.anchoredPosition = val9;
					Image component = val7.GetComponent<Image>();
					RoundedSprite.Apply(component, 32f);
					bool flag20 = component == null;
					num9 = 32f;
					val10 = val9;
					num6 = 0;
					val = (UnityEngine.Object)(object)0;
					array = null;
					val2 = (UnityEngine.Object)(object)component;
					if (!flag20)
					{
						val10 = (Vector2)memoColor;
						object obj10 = default;
						((Graphic)component).color = obj10;
						((Graphic)component).raycastTarget = false;
						HorizontalLayoutGroup component2 = val7.GetComponent<HorizontalLayoutGroup>();
						int num10 = default;
						RectOffset val11 = new RectOffset(24, 26, 12, num10);
						bool flag21 = component2 == null;
						num9 = 32f;
						num6 = 12;
						val = (UnityEngine.Object)(object)24;
						array = (Type[])26;
						val2 = (UnityEngine.Object)(object)val11;
						if (!flag21)
						{
							((LayoutGroup)component2).padding = val11;
							((HorizontalOrVerticalLayoutGroup)component2).spacing = 22f;
							((LayoutGroup)component2).childAlignment = (TextAnchor)4;
							((HorizontalOrVerticalLayoutGroup)component2).childControlHeight = true;
							((HorizontalOrVerticalLayoutGroup)component2).childControlWidth = true;
							((HorizontalOrVerticalLayoutGroup)component2).childForceExpandHeight = false;
							((HorizontalOrVerticalLayoutGroup)component2).childForceExpandWidth = false;
							ContentSizeFitter component3 = val7.GetComponent<ContentSizeFitter>();
							bool flag22 = component3 == null;
							num9 = 22f;
							num6 = 12;
							val = (UnityEngine.Object)(object)0;
							array = null;
							val2 = (UnityEngine.Object)(object)val7;
							if (!flag22)
							{
								component3.verticalFit = (FitMode)2;
								component3.horizontalFit = (FitMode)2;
								CanvasGroup val12 = (memoGroup = val7.GetComponent<CanvasGroup>());
								bool flag23 = memoGroup == null;
								num9 = 22f;
								num6 = 12;
								val = (UnityEngine.Object)(object)val12;
								array = null;
								val2 = (UnityEngine.Object)(object)memoGroup;
								if (!flag23)
								{
									memoGroup.alpha = 0f;
									bool flag24 = memoGroup == null;
									num9 = 0f;
									num6 = 12;
									val = (UnityEngine.Object)(object)val12;
									array = null;
									val2 = (UnityEngine.Object)(object)memoGroup;
									if (!flag24)
									{
										memoGroup.blocksRaycasts = false;
										bool flag25 = memoGroup == null;
										num9 = 0f;
										num6 = 12;
										val = null;
										array = null;
										val2 = (UnityEngine.Object)(object)memoGroup;
										if (!flag25)
										{
											memoGroup.interactable = false;
											float num11 = (float)memoFontSize * 0.85f;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
											val10 = (Vector2)titleColor;
											int num12 = default;
											Text val13 = CreateText((Transform)(object)memo, "Title", num12, (Color)num10);
											memoTitle = val13;
											Type[] array3 = new Type[3];
											Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
											bool flag26 = array3 == null;
											num9 = 0f;
											num6 = num12;
											val = null;
											array = (Type[])(object)"Title";
											val2 = (UnityEngine.Object)(object)typeof(RectTransform);
											if (!flag26)
											{
												if ((object)typeFromHandle6 != null)
												{
													nint num13 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1748 @ rdx_v101 (Il2CppClass<System.Type[]>)+40]");
													object obj11 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj12 = default;
													bool flag27 = obj12 == null;
													num9 = 0f;
													num6 = num12;
													array = (Type[])(object)"Title";
													Type type10 = typeFromHandle6;
													if (flag27)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type11 = default;
														throw type11;
													}
												}
												array3[0] = typeFromHandle6;
												Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
												if ((object)typeFromHandle7 != null)
												{
													nint num14 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1776 @ rdx_v99 (Il2CppClass<System.Type[]>)+40]");
													object obj13 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj14 = default;
													bool flag28 = obj14 == null;
													num9 = 0f;
													num6 = num12;
													array = (Type[])(object)"Title";
													Type type12 = typeFromHandle7;
													if (flag28)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type13 = default;
														throw type13;
													}
												}
												array3[1] = typeFromHandle7;
												Type typeFromHandle8 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
												if ((object)typeFromHandle8 != null)
												{
													nint num15 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1804 @ rdx_v97 (Il2CppClass<System.Type[]>)+40]");
													object obj15 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj16 = default;
													bool flag29 = obj16 == null;
													num9 = 0f;
													num6 = num12;
													array = (Type[])(object)"Title";
													Type type14 = typeFromHandle8;
													if (flag29)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														IntPtr intPtr = default;
														throw intPtr;
													}
												}
												array3[2] = typeFromHandle8;
												GameObject val14 = new GameObject("Divider", array3);
												bool flag30 = val14 == null;
												num9 = 0f;
												num6 = 0;
												val = (UnityEngine.Object)(object)"Divider";
												array = array3;
												val2 = (UnityEngine.Object)(object)val14;
												if (!flag30)
												{
													Transform transform3 = val14.transform;
													bool flag31 = transform3 == null;
													num9 = 0f;
													num6 = 0;
													val = null;
													array = array3;
													val2 = (UnityEngine.Object)(object)val14;
													if (!flag31)
													{
														transform3.SetParent((Transform)(object)memo, false);
														LayoutElement component4 = val14.GetComponent<LayoutElement>();
														bool flag32 = component4 == null;
														num9 = 0f;
														num6 = 0;
														val = (UnityEngine.Object)(object)0;
														array = null;
														val2 = (UnityEngine.Object)(object)val14;
														if (!flag32)
														{
															component4.preferredWidth = 2f;
															nint num16 = (nint)component4;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1829 @ r8_v49 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
															array = (Type[])0;
															component4.preferredHeight = memoFontSize;
															Image component5 = val14.GetComponent<Image>();
															num9 = (float)entryColor;
															bool flag33 = component5 == null;
															num6 = 0;
															val = (UnityEngine.Object)(object)0;
															val2 = (UnityEngine.Object)(object)val14;
															if (!flag33)
															{
																((Graphic)component5).color = obj10;
																((Graphic)component5).raycastTarget = false;
																val7.SetActive(false);
																return;
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_0f80;
		IL_0583:
		bool flag34 = memo == null;
		num6 = 0;
		array = array2;
		val2 = (UnityEngine.Object)(object)memo;
		if (!flag34)
		{
			((Transform)memo).SetParent(val6, false);
			bool flag35 = val6 == null;
			num6 = 0;
			val = (UnityEngine.Object)(object)val6;
			array = null;
			val2 = (UnityEngine.Object)(object)memo;
			if (!flag35)
			{
				Transform val15 = val6.Find("Dialogue");
				bool flag36 = (UnityEngine.Object)(object)val15 != (UnityEngine.Object)null;
				bool flag37 = !flag36;
				val = null;
				array = null;
				if (flag37)
				{
					goto IL_06f6;
				}
				bool flag38 = val15 == null;
				num6 = 0;
				val = null;
				array = null;
				val2 = (UnityEngine.Object)(object)val15;
				if (!flag38)
				{
					int siblingIndex = val15.GetSiblingIndex();
					bool flag39 = memo == null;
					num6 = 0;
					val = null;
					array = null;
					val2 = (UnityEngine.Object)(object)val15;
					if (!flag39)
					{
						((Transform)memo).SetSiblingIndex(siblingIndex);
						val = (UnityEngine.Object)(object)siblingIndex;
						array = null;
						goto IL_06f6;
					}
				}
			}
		}
		goto IL_0f80;
		IL_0f80:
		throw new NullReferenceException();
	}

	private Text CreateText(Transform parent, string name, int size, Color color)
	{
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = name;
		int num = size;
		string text2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v159 @ rdx_v29 (Il2CppClass<System.Type[]>)+40]");
				text2 = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				text = name;
				num = size;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
				if ((object)typeFromHandle2 != null)
				{
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v326 @ rdx_v27 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					text = name;
					num = size;
					Type type2 = typeFromHandle2;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj4 = default;
						throw obj4;
					}
				}
				if (array.Length > 1)
				{
					array[1] = typeFromHandle2;
					GameObject val = new GameObject(name, array);
					bool flag4 = val == null;
					text = (string)(object)array;
					num = 0;
					text2 = name;
					runtimeTypeHandle = (RuntimeTypeHandle)val;
					if (!flag4)
					{
						Transform transform = val.transform;
						bool flag5 = transform == null;
						text = (string)(object)array;
						num = 0;
						text2 = null;
						runtimeTypeHandle = (RuntimeTypeHandle)val;
						if (!flag5)
						{
							transform.SetParent(parent, false);
							Text component = val.GetComponent<Text>();
							Font currentFont = LanguageManager.GetCurrentFont();
							Font font;
							if ((UnityEngine.Object)(object)currentFont != (UnityEngine.Object)null)
							{
								font = LanguageManager.GetCurrentFont();
								text2 = null;
								runtimeTypeHandle = (RuntimeTypeHandle)0;
							}
							else
							{
								font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
								text2 = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
							}
							bool flag6 = component == null;
							text = null;
							num = 0;
							if (!flag6)
							{
								component.font = font;
								component.fontSize = size;
								object obj5 = default;
								((Graphic)component).color = obj5;
								component.alignment = (TextAnchor)4;
								component.horizontalOverflow = (HorizontalWrapMode)1;
								((Graphic)component).raycastTarget = false;
								return component;
							}
						}
					}
					goto IL_0389;
				}
			}
			return (Text)(object)new IndexOutOfRangeException();
		}
		goto IL_0389;
		IL_0389:
		throw new NullReferenceException();
	}

	private unsafe void ClearEntries()
	{
		bool flag = entries == null;
		ArinRequest arinRequest = this;
		if (!flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			object obj = default;
			while (enumerator.MoveNext())
			{
				bool flag2 = obj == null;
				Object val = (UnityEngine.Object)(object)(&enumerator);
				if (!flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ stack_-30+28]");
					if ((UnityEngine.Object)(object)0 != (UnityEngine.Object)null)
					{
						if (obj == null)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ stack_-30+28]");
						if ((nint)0 == 0)
						{
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ stack_-30+28]");
						GameObject gameObject = ((Component)0).gameObject;
						Object.Destroy((UnityEngine.Object)(object)gameObject);
					}
					continue;
				}
				throw new NullReferenceException();
			}
			((List<Entry>.Enumerator*)(&enumerator))->Dispose();
			arinRequest = (ArinRequest)(object)entries;
			if (entries != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v81 @ rcx_v5 (ArinRequest)+1C]");
				_ = (nint)0 + (nint)1;
				((MonoBehaviour)arinRequest).m_CancellationTokenSource = null;
				if ((nint)((MonoBehaviour)arinRequest).m_CancellationTokenSource > 0)
				{
					Array.Clear((Array)(nint)((UnityEngine.Object)arinRequest).m_CachedPtr, 0, (int)((MonoBehaviour)arinRequest).m_CancellationTokenSource);
				}
				return;
			}
		}
		throw new NullReferenceException();
	}

	private unsafe void BuildEntries()
	{
		if (!((UnityEngine.Object)(object)memo != (UnityEngine.Object)null))
		{
			return;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator = default;
		object obj = default;
		Color color = default;
		do
		{
			if (enumerator.MoveNext())
			{
				bool flag = obj == null;
				List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
				if (!flag)
				{
					RectTransform parent = memo;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v216 @ stack_-38+10]");
					Text val = CreateText((Transform)(object)parent, (string)0, memoFontSize, color);
					continue;
				}
				throw new NullReferenceException();
			}
			((List<Entry>.Enumerator*)(&enumerator))->Dispose();
			RefreshMemo();
			return;
		}
		while (obj != null);
		throw new NullReferenceException();
	}

	private unsafe void RefreshMemo()
	{
		if (!((UnityEngine.Object)(object)memo != (UnityEngine.Object)null))
		{
			return;
		}
		Font currentFont = LanguageManager.GetCurrentFont();
		Text[] componentsInChildren = ((Component)memo).GetComponentsInChildren<Text>(true);
		List<object>.Enumerator enumerator = (List<object>.Enumerator)0;
		for (List<object>.Enumerator enumerator2 = (List<object>.Enumerator)0; enumerator2 < (object)componentsInChildren.Length; enumerator2 = enumerator)
		{
			if ((UnityEngine.Object)(object)currentFont != (UnityEngine.Object)null)
			{
				componentsInChildren[enumerator].font = currentFont;
			}
			enumerator = (List<object>.Enumerator)(enumerator + 1);
		}
		Text val = memoTitle;
		string text = LanguageManager.GetText("request_title");
		nint num = (nint)val;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v565 @ r8_v12 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
		object obj = 0;
		val.text = text;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator4 = default;
		List<object>.Enumerator enumerator3 = enumerator4;
		List<object>.Enumerator enumerator5 = default;
		object obj2 = default;
		object arg = default;
		object arg2 = default;
		while (true)
		{
			if (enumerator5.MoveNext())
			{
				bool flag = obj2 == null;
				List<object>.Enumerator enumerator6 = (List<object>.Enumerator)(&enumerator5);
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
					if (!((UnityEngine.Object)(object)0 != (UnityEngine.Object)null))
					{
						continue;
					}
					bool flag2 = obj2 == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
					enumerator6 = (List<object>.Enumerator)0;
					if (!flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+10]");
						bool flag3 = (string)0 != "pose";
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
						object obj3 = 0;
						if (flag3)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+10]");
							string key = "part_" + (string)0;
							string text2 = LanguageManager.GetText(key);
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							string text3 = $"{text2} {arg}/{arg2}";
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
							bool flag4 = (nint)0 == 0;
							enumerator6 = (List<object>.Enumerator)"{0} {1}/{2}";
							if (flag4)
							{
								throw new NullReferenceException();
							}
							object obj4 = obj3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v841 @ r8_v24+5E8]");
							obj = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v841 @ r8_v24+5E8] (should have been resolved before IL gen)");
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+1C]");
							nint num2 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+18]");
							if (num2 == 0)
							{
								enumerator3 = (List<object>.Enumerator)doneColor;
							}
							else
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+1C]");
								nint num3 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+18]");
								if (num3 > 0)
								{
									enumerator3 = (List<object>.Enumerator)overColor;
								}
								else
								{
									enumerator3 = (List<object>.Enumerator)entryColor;
								}
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
							enumerator6 = (List<object>.Enumerator)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
							if ((nint)0 == 0)
							{
								break;
							}
							List<object> list = enumerator6._list;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v861 @ r8_v26 (System.Collections.Generic.List`1<System.Object>)+2A8] (should have been resolved before IL gen)");
						}
						else
						{
							string text4 = LanguageManager.GetText("request_pose_memo");
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
							bool flag5 = (nint)0 == 0;
							enumerator6 = (List<object>.Enumerator)"request_pose_memo";
							if (flag5)
							{
								throw new NullReferenceException();
							}
							object obj5 = obj3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v833 @ r8_v18+5E8]");
							obj = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v833 @ r8_v18+5E8] (should have been resolved before IL gen)");
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
							enumerator6 = (List<object>.Enumerator)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v671 @ stack_-58+28]");
							if ((nint)0 == 0)
							{
								throw new NullReferenceException();
							}
							List<object> list2 = enumerator6._list;
							enumerator3 = (List<object>.Enumerator)entryColor;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v839 @ r8_v20 (System.Collections.Generic.List`1<System.Object>)+2A8] (should have been resolved before IL gen)");
						}
						continue;
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<Entry>.Enumerator*)(&enumerator5))->Dispose();
			return;
		}
		throw new NullReferenceException();
	}

	private void FadeMemo(float target)
	{
		if (!((UnityEngine.Object)(object)memo != (UnityEngine.Object)null))
		{
			return;
		}
		GameObject gameObject = ((Component)memo).gameObject;
		if (gameObject.activeInHierarchy)
		{
			if (dimRoutine != null)
			{
				((MonoBehaviour)this).StopCoroutine(dimRoutine);
			}
			_003CFadeMemoRoutine_003Ed__172 obj = new _003CFadeMemoRoutine_003Ed__172(0);
			obj._003C_003E4__this = this;
			obj.target = target;
			Coroutine val = ((MonoBehaviour)this).StartCoroutine((IEnumerator)obj);
			dimRoutine = val;
		}
	}

	[IteratorStateMachine(typeof(_003CFadeMemoRoutine_003Ed__172))]
	private IEnumerator FadeMemoRoutine(float target)
	{
		_003CFadeMemoRoutine_003Ed__172 obj = new _003CFadeMemoRoutine_003Ed__172(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.target = target;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CMemoInAfterTip_003Ed__173))]
	private IEnumerator MemoInAfterTip()
	{
		_003CMemoInAfterTip_003Ed__173 obj = new _003CMemoInAfterTip_003Ed__173(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CMemoInRoutine_003Ed__174))]
	private IEnumerator MemoInRoutine()
	{
		_003CMemoInRoutine_003Ed__174 obj = new _003CMemoInRoutine_003Ed__174(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CMemoResultRoutine_003Ed__175))]
	private IEnumerator MemoResultRoutine(bool obeyed)
	{
		_003CMemoResultRoutine_003Ed__175 obj = new _003CMemoResultRoutine_003Ed__175(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.obeyed = obeyed;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	[IteratorStateMachine(typeof(_003CMemoOutRoutine_003Ed__176))]
	private IEnumerator MemoOutRoutine(bool obeyed)
	{
		_003CMemoOutRoutine_003Ed__176 obj = new _003CMemoOutRoutine_003Ed__176(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.obeyed = obeyed;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	public ArinRequest()
	{
		_ = 3860602666L;
		partsMax = 3;
		countPerPartMax = 3;
		maxRejectChance = 40f;
		sGain = 0.5f;
		dozeAskRelaxationLoss = 10f;
		hushHighArousal = 70f;
		hushMGain = 0.5f;
		talkIdleAlpha = 0.6f;
		cutIdleAlpha = 0.8f;
		firstDelay = 1.5f;
		nextDelay = 0.6f;
		poseChangeDelay = 2f;
		_ = 3263954944L;
		memoFontSize = 28;
		_ = 4284633841L;
		Color val = default;
		memoColor = val;
		_ = 4290304756L;
		titleColor = val;
		_ = 4285253887L;
		entryColor = val;
		_ = 4284700389L;
		doneColor = val;
		overColor = val;
		List<Entry> list = new List<Entry>();
		entries = list;
		nextOrderKind = "first";
		talkHiddenAt = -1f;
		_003CCancelledOrderParts_003Ek__BackingField = "";
		targetsHeld = true;
		pausedTimeScale = -1f;
		((MonoBehaviour)this)..ctor();
	}
}
