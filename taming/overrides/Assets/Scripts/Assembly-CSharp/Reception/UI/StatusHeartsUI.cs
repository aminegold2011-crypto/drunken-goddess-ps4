using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class StatusHeartsUI : MonoBehaviour
	{
		[Serializable]
		[CompilerGenerated]
		private sealed class _003C_003Ec
		{
			public static readonly _003C_003Ec _003C_003E9;

			public static Func<float, string> _003C_003E9__11_1;

			public static Func<float, string> _003C_003E9__11_0;

			public static Func<float, string> _003C_003E9__11_2;

			static _003C_003Ec()
			{
				_003C_003Ec obj = new _003C_003Ec();
				_003C_003E9 = obj;
			}

			internal string _003CUpdate_003Eb__11_1(float v)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A697F]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				return $"Lv.{arg}";
			}

			internal string _003CUpdate_003Eb__11_0(float v)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6980]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				return $"{arg}%";
			}

			internal string _003CUpdate_003Eb__11_2(float v)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6981]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if (!(0f < v))
				{
					return "0%";
				}
				if (!(v < 100f))
				{
					return "100%";
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				return $"{arg:F1}%";
			}
		}

		public HeartGauge obedienceHeart;

		public HeartGauge arousalHeart;

		public HeartGauge orgasmHeart;

		public Image obedienceFillImage;

		public ExpFullPulse obediencePulse;

		public ExpFullPulse arousalFullPulse;

		public ExpFullPulse orgasmFullPulse;

		private const float OrgasmPulseHoldSeconds = 7f;

		private bool orgasmClimaxLatched;

		private float orgasmPulseEndTime = -1f;

		private bool demoCapNotified;

		private int lastObservedLevel = -1;

		private void Awake()
		{
			if (arousalFullPulse == null && arousalHeart != null)
			{
				ExpFullPulse component = arousalHeart.GetComponent<ExpFullPulse>();
				arousalFullPulse = component;
			}
			if (orgasmFullPulse == null && orgasmHeart != null)
			{
				ExpFullPulse component2 = orgasmHeart.GetComponent<ExpFullPulse>();
				orgasmFullPulse = component2;
			}
			if (obedienceHeart != null)
			{
				ObedienceLevelHint component3 = obedienceHeart.GetComponent<ObedienceLevelHint>();
				if (component3 == null)
				{
					GameObject gameObject = obedienceHeart.gameObject;
					ObedienceLevelHint obedienceLevelHint = gameObject.AddComponent<ObedienceLevelHint>();
				}
			}
		}

		private void Update()
		{
			//IL_0101: Expected Obj, but got I4
			//IL_009e: Expected F4, but got I4
			//IL_00b3: Expected F4, but got I4
			//IL_0166: Expected F4, but got I4
			//IL_01fb: Expected F4, but got I4
			//IL_0210: Expected F4, but got I4
			//IL_0528: Expected Obj, but got I4
			//IL_058c: Expected Obj, but got I4
			//IL_05a3: Expected Obj, but got I4
			//IL_0775: Expected Obj, but got I4
			//IL_078c: Expected Obj, but got I4
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			bool tweenNumber = default;
			if (obedienceHeart != null)
			{
				float expProgress = gameStateManager.State.GetExpProgress01();
				Func<float, string> func = _003C_003Ec._003C_003E9__11_1;
				if (_003C_003Ec._003C_003E9__11_1 == null)
				{
					func = (_003C_003Ec._003C_003E9__11_1 = (Func<float, string>)(Func<float, object>)((float v) =>
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A697F]");
						if ((nint)0 == 0)
						{
							_ = 1;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg2 = default;
						return $"Lv.{arg2}";
					}));
				}
				obedienceHeart.SetValue(expProgress, gameState.obedienceLevel, func, tweenNumber);
				float num = expProgress;
				float num2 = gameState.obedienceLevel;
				Func<float, string> func2 = func;
			}
			if (obedienceFillImage != null)
			{
				object obj = gameState.obedienceLevel - 1;
				float num3 = (float)obj / 29f;
				if (!(0f > num3))
				{
					if (num3 > 1f)
					{
						num3 = 1f;
					}
				}
				else
				{
					num3 = 0f;
				}
				Material material = obedienceFillImage.material;
				material.SetFloat("_Saturation", num3);
				float num2 = num3;
				Func<float, string> func2 = null;
			}
			if (arousalHeart != null)
			{
				Func<float, string> func3 = _003C_003Ec._003C_003E9__11_0;
				float num4 = (float)gameState.arousal / 100f;
				if (_003C_003Ec._003C_003E9__11_0 == null)
				{
					func3 = (_003C_003Ec._003C_003E9__11_0 = (Func<float, string>)(Func<float, object>)((float v) =>
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6980]");
						if ((nint)0 == 0)
						{
							_ = 1;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg2 = default;
						return $"{arg2}%";
					}));
				}
				arousalHeart.SetValue(num4, gameState.arousal, func3, tweenNumber);
				float num = num4;
				float num2 = gameState.arousal;
				Func<float, string> func2 = func3;
			}
			if (orgasmHeart != null)
			{
				if (!(gameState.orgasm < 100f))
				{
					orgasmClimaxLatched = true;
				}
				float num5 = gameState.orgasm;
				if (orgasmClimaxLatched)
				{
					if (!(0f > orgasmPulseEndTime))
					{
						float time = Time.time;
						if (!(orgasmPulseEndTime > time))
						{
							orgasmClimaxLatched = false;
							orgasmPulseEndTime = -1f;
						}
						else
						{
							num5 = 100f;
						}
					}
					else
					{
						HeartGauge heartGauge = orgasmHeart;
						bool flag = heartGauge.shownValue < 99.95f;
						num5 = 100f;
						if (!flag)
						{
							float time2 = Time.time;
							float num6 = time2 + 7f;
							orgasmPulseEndTime = num6;
							num5 = 100f;
						}
					}
				}
				float num7 = num5 / 100f;
				Func<float, string> func4 = _003C_003Ec._003C_003E9__11_2;
				if (_003C_003Ec._003C_003E9__11_2 == null)
				{
					func4 = (_003C_003Ec._003C_003E9__11_2 = (Func<float, string>)(Func<float, object>)((float v) =>
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6981]");
						if ((nint)0 == 0)
						{
							_ = 1;
						}
						if (!(0f < v))
						{
							return "0%";
						}
						if (!(v < 100f))
						{
							return "100%";
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg2 = default;
						return $"{arg2:F1}%";
					}));
				}
				orgasmHeart.SetValue(num7, num5, func4, tweenNumber);
				float num = num7;
				float num2 = num5;
				Func<float, string> func2 = func4;
			}
			if (arousalFullPulse != null && arousalHeart != null)
			{
				if (gameState.arousal >= 100)
				{
					HeartGauge heartGauge2 = arousalHeart;
					if (!(heartGauge2.shownValue < 99.95f))
					{
						arousalFullPulse.StartPulse();
						goto IL_0469;
					}
				}
				arousalFullPulse.StopPulse();
			}
			goto IL_0469;
			IL_069c:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A697D]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (gameState.levelUpThisSession && !gameState.levelUpNotified)
			{
				gameState.levelUpNotified = true;
				string text = LangManager.T("log.level_up");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
					Func<float, string> func2 = null;
				}
			}
			if (demoCapNotified || !DataManager.IsDemo)
			{
				return;
			}
			bool isDemo = DataManager.IsDemo;
			object obj2 = 20;
			if (!isDemo)
			{
				obj2 = 30;
			}
			if (gameState.obedienceLevel >= (nint)obj2)
			{
				demoCapNotified = true;
				string text2 = LangManager.T("log.demo_level_cap");
				if (!text2.StartsWith("["))
				{
					int maxObedienceLevel = GameState.MaxObedienceLevel;
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					string text3 = string.Format(text2, arg);
					SystemLog.Log(text3);
				}
			}
			return;
			IL_0639:
			if (!gameState.expFullNotified)
			{
				gameState.expFullNotified = true;
				string text4 = LangManager.T("log.exp_full");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text4);
					Func<float, string> func2 = null;
				}
			}
			goto IL_069c;
			IL_092c:
			float expProgress2 = gameStateManager.State.GetExpProgress01();
			bool flag2 = expProgress2 < 1f;
			bool flag3 = false;
			if (!flag2)
			{
				bool isDemo2 = DataManager.IsDemo;
				object obj3 = 20;
				if (!isDemo2)
				{
					obj3 = 30;
				}
				bool flag4 = gameState.obedienceLevel >= (nint)obj3;
				flag3 = false;
				if (!flag4)
				{
					bool flag5 = !gameState.levelUpThisSession;
					flag3 = flag5;
				}
			}
			if (obediencePulse != null)
			{
				if (flag3)
				{
					obediencePulse.StartPulse();
					goto IL_0639;
				}
				obediencePulse.StopPulse();
			}
			else if (flag3)
			{
				goto IL_0639;
			}
			goto IL_069c;
			IL_0469:
			if (orgasmFullPulse != null)
			{
				ExpFullPulse expFullPulse;
				if (!(orgasmPulseEndTime > 0f))
				{
					expFullPulse = orgasmFullPulse;
				}
				else
				{
					float time3 = Time.time;
					float num = orgasmPulseEndTime;
					bool flag6 = orgasmPulseEndTime < time3;
					float num8 = orgasmPulseEndTime - time3;
					bool flag7 = num8 == 0f;
					bool flag8 = !flag6;
					bool flag9 = !flag7;
					object obj4 = flag9 & flag8;
					expFullPulse = orgasmFullPulse;
					if (obj4 != null)
					{
						orgasmFullPulse.StartPulse();
						goto IL_092c;
					}
				}
				expFullPulse.StopPulse();
			}
			goto IL_092c;
		}

		private void CheckDemoCap(GameState state)
		{
			//IL_0043: Expected Obj, but got I4
			//IL_005a: Expected Obj, but got I4
			if (demoCapNotified || !DataManager.IsDemo)
			{
				return;
			}
			bool isDemo = DataManager.IsDemo;
			object obj = 20;
			if (!isDemo)
			{
				obj = 30;
			}
			if (state.obedienceLevel >= (nint)obj)
			{
				demoCapNotified = true;
				string text = LangManager.T("log.demo_level_cap");
				if (!text.StartsWith("["))
				{
					int maxObedienceLevel = GameState.MaxObedienceLevel;
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					string text2 = string.Format(text, arg);
					SystemLog.Log(text2);
				}
			}
		}

		private void CheckExpFull(GameState state)
		{
			//IL_0046: Expected Obj, but got I4
			//IL_005d: Expected Obj, but got I4
			float expProgress = state.GetExpProgress01();
			bool flag2;
			if (!(expProgress < 1f))
			{
				bool isDemo = DataManager.IsDemo;
				object obj = 20;
				if (!isDemo)
				{
					obj = 30;
				}
				if (state.obedienceLevel < (nint)obj)
				{
					bool flag = !state.levelUpThisSession;
					flag2 = flag;
					goto IL_0091;
				}
			}
			flag2 = false;
			goto IL_0091;
			IL_0091:
			if (obediencePulse != null)
			{
				if (!flag2)
				{
					obediencePulse.StopPulse();
					return;
				}
				obediencePulse.StartPulse();
			}
			else if (!flag2)
			{
				return;
			}
			if (!state.expFullNotified)
			{
				state.expFullNotified = true;
				string text = LangManager.T("log.exp_full");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
			}
		}

		private void CheckLevelUp(GameState state)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A697D]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state.levelUpThisSession && !state.levelUpNotified)
			{
				state.levelUpNotified = true;
				string text = LangManager.T("log.level_up");
				if ((object)SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
			}
		}

		public StatusHeartsUI()
		{
			//IL_001a: Expected I4, but got I8
		}
	}
}
