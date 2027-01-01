using System;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class StatusHeartsUI : MonoBehaviour
	{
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
				arousalFullPulse = arousalHeart.GetComponent<ExpFullPulse>();
			}
			if (orgasmFullPulse == null && orgasmHeart != null)
			{
				orgasmFullPulse = orgasmHeart.GetComponent<ExpFullPulse>();
			}
			if (obedienceHeart != null)
			{
				ObedienceLevelHint obedienceLevelHint = obedienceHeart.GetComponent<ObedienceLevelHint>();
				if (obedienceLevelHint == null)
				{
					obedienceHeart.gameObject.AddComponent<ObedienceLevelHint>();
				}
			}
		}

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if (gameStateManager == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameState == null)
			{
				return;
			}
			// Recovered IL loads an unassigned bool local (ldloc 19) at all three
			// HeartGauge.SetValue call sites (IL_0095, IL_01f2, IL_036f); no store to
			// local 19 survives anywhere in Update. HeartGauge.SetValue marks its
			// tweenNumber parameter ([4]) optional with default true and initializes
			// numberTweened=true in the ctor, and the 99.95 ShownValue gates below are
			// only meaningful while number tweening is enabled. true is therefore the
			// evidence-backed reconstruction (the exact constant store is lost in IL).
			bool tweenNumber = true;
			if (obedienceHeart != null)
			{
				float expProgress = gameStateManager.State.GetExpProgress01();
				obedienceHeart.SetValue(expProgress, gameState.obedienceLevel, delegate(float v)
				{
					return string.Format("Lv.{0}", Mathf.RoundToInt(v));
				}, tweenNumber);
			}
			if (obedienceFillImage != null)
			{
				float num3 = (float)(gameState.obedienceLevel - 1) / 29f;
				if (0f > num3)
				{
					num3 = 0f;
				}
				else if (num3 > 1f)
				{
					num3 = 1f;
				}
				obedienceFillImage.material.SetFloat("_Saturation", num3);
			}
			if (arousalHeart != null)
			{
				float num4 = (float)gameState.arousal / 100f;
				arousalHeart.SetValue(num4, gameState.arousal, delegate(float v)
				{
					return string.Format("{0}%", Mathf.RoundToInt(v));
				}, tweenNumber);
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
						// HeartGauge::shownValue is private in the recovered metadata;
						// the public ShownValue getter (RVA 0xd8558) returns the field.
						bool flag = orgasmHeart.ShownValue < 99.95f;
						num5 = 100f;
						if (!flag)
						{
							orgasmPulseEndTime = Time.time + 7f;
							num5 = 100f;
						}
					}
				}
				float num7 = num5 / 100f;
				orgasmHeart.SetValue(num7, num5, delegate(float v)
				{
					if (!(0f < v))
					{
						return "0%";
					}
					if (!(v < 100f))
					{
						return "100%";
					}
					return string.Format("{0:F1}%", v);
				}, tweenNumber);
			}
			if (arousalFullPulse != null && arousalHeart != null)
			{
				if (gameState.arousal >= 100 && !(arousalHeart.ShownValue < 99.95f))
				{
					arousalFullPulse.StartPulse();
				}
				else
				{
					arousalFullPulse.StopPulse();
				}
			}
			if (orgasmFullPulse != null)
			{
				if (orgasmPulseEndTime > Time.time)
				{
					orgasmFullPulse.StartPulse();
				}
				else
				{
					orgasmFullPulse.StopPulse();
				}
			}
			float expProgress2 = gameStateManager.State.GetExpProgress01();
			bool flag3 = expProgress2 >= 1f && gameState.obedienceLevel < (DataManager.IsDemo ? 20 : 30) && !gameState.levelUpThisSession;
			if (flag3)
			{
				if (obediencePulse != null)
				{
					obediencePulse.StartPulse();
				}
				if (!gameState.expFullNotified)
				{
					gameState.expFullNotified = true;
					string text4 = LangManager.T("log.exp_full");
					if (SystemLog.Instance != null)
					{
						SystemLog.Instance.Add(text4);
					}
				}
			}
			else if (obediencePulse != null)
			{
				obediencePulse.StopPulse();
			}
			if (gameState.levelUpThisSession && !gameState.levelUpNotified)
			{
				gameState.levelUpNotified = true;
				string text = LangManager.T("log.level_up");
				if (SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
			}
			if (demoCapNotified || !DataManager.IsDemo)
			{
				return;
			}
			int num = DataManager.IsDemo ? 20 : 30;
			if (gameState.obedienceLevel >= num)
			{
				demoCapNotified = true;
				string text2 = LangManager.T("log.demo_level_cap");
				if (!text2.StartsWith("["))
				{
					string text3 = string.Format(text2, GameState.MaxObedienceLevel);
					SystemLog.Log(text3);
				}
			}
		}

		private void CheckDemoCap(GameState state)
		{
			if (demoCapNotified || !DataManager.IsDemo)
			{
				return;
			}
			int num = DataManager.IsDemo ? 20 : 30;
			if (state.obedienceLevel >= num)
			{
				demoCapNotified = true;
				string text = LangManager.T("log.demo_level_cap");
				if (!text.StartsWith("["))
				{
					string text2 = string.Format(text, GameState.MaxObedienceLevel);
					SystemLog.Log(text2);
				}
			}
		}

		private void CheckExpFull(GameState state)
		{
			float expProgress = state.GetExpProgress01();
			int num = DataManager.IsDemo ? 20 : 30;
			bool flag2 = expProgress >= 1f && state.obedienceLevel < num && !state.levelUpThisSession;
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
				if (SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
			}
		}

		private void CheckLevelUp(GameState state)
		{
			if (state.levelUpThisSession && !state.levelUpNotified)
			{
				state.levelUpNotified = true;
				string text = LangManager.T("log.level_up");
				if (SystemLog.Instance != null)
				{
					SystemLog.Instance.Add(text);
				}
			}
		}
	}
}
