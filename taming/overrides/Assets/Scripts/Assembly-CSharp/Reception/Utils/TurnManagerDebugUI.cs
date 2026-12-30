using System;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using Reception.UI;
using UnityEngine;

namespace Reception.Utils
{
	public class TurnManagerDebugUI : MonoBehaviour
	{
		private Vector2 scrollPosition;

		private unsafe void OnGUI()
		{
			//IL_0072: Expected Obj, but got I4
			//IL_00b5: Expected VT, but got Ref
			//IL_0212: Expected F4, but got I4
			//IL_022d: Expected I4, but got Obj
			//IL_0293: Expected F4, but got I4
			//IL_02ae: Expected I4, but got Obj
			//IL_03d2: Expected Obj, but got I4
			//IL_04ba: Expected F4, but got I4
			//IL_04da: Expected I4, but got Obj
			//IL_0431: Expected Obj, but got I4
			//IL_046b: Expected Obj, but got I4
			//IL_05e2: Expected Obj, but got I4
			//IL_0490: Expected Obj, but got I4
			//IL_065b: Expected Obj, but got I4
			//IL_06f2: Expected Obj, but got Ref
			//IL_070d: Expected VT, but got Obj
			//IL_0bad: Expected Obj, but got I4
			GameStateManager gameStateManager = GameStateManager.Instance;
			GameState gameState = (((object)GameStateManager.Instance == null) ? null : gameStateManager.State);
			if (!(TurnManager.Instance != null) || gameState == null)
			{
				return;
			}
			if (Screen.height - 20 < 700)
			{
				return;
			}
			GUISkin skin = GUI.skin;
			GUIStyle box = skin.box;
			// HYPOTHESIS: Cpp2IL lost the Rect literal (local 117); debug panel spans the screen with a 10px inset.
			GUILayout.BeginArea(new Rect(10f, 10f, Screen.width - 20f, Screen.height - 40f), box);
			GUILayoutOption[] options = Array.Empty<GUILayoutOption>();
			Vector2 vector2 = default;
			Vector2 vector = (scrollPosition = GUILayout.BeginScrollView(vector2, options));
			GUILayoutOption[] options2 = Array.Empty<GUILayoutOption>();
			GUILayout.Label("=== Turn Manager Debug ===", options2);
			string text = $"Turn: {TurnManager.Instance.TurnNumber}";
			GUILayoutOption[] options3 = Array.Empty<GUILayoutOption>();
			GUILayout.Label(text, options3);
			string text2 = TurnManager.FormatTime(gameState.timeLeftSeconds);
			string text3 = "Time Left: " + text2;
			GUILayoutOption[] options4 = Array.Empty<GUILayoutOption>();
			GUILayout.Label(text3, options4);
			string text4 = $"Ended: {TurnManager.Instance.IsEnded}";
			GUILayoutOption[] options5 = Array.Empty<GUILayoutOption>();
			GUILayout.Label(text4, options5);
			GUILayout.Space(8f);
			GUILayoutOption[] options6 = Array.Empty<GUILayoutOption>();
			GUILayout.Label("Heart value (Debug):", options6);
			GUILayoutOption[] array = Array.Empty<GUILayoutOption>();
			float num2 = GUILayout.HorizontalSlider(gameState.obedienceLevel, 1f, 30f, array);
			gameState.obedienceLevel = (int)num2;
			string text5 = $"  Lv: {gameState.obedienceLevel}";
			GUILayoutOption[] options7 = Array.Empty<GUILayoutOption>();
			GUILayout.Label(text5, options7);
			GUILayoutOption[] array2 = Array.Empty<GUILayoutOption>();
			float num3 = GUILayout.HorizontalSlider(gameState.obedienceExp, 0f, 100f, array2);
			gameState.obedienceExp = (int)num3;
			string text6 = $"  Exp: {gameState.obedienceExp}";
			GUILayoutOption[] options8 = Array.Empty<GUILayoutOption>();
			GUILayout.Label(text6, options8);
			GUILayoutOption[] options9 = Array.Empty<GUILayoutOption>();
			GUILayout.BeginHorizontal(options9);
			GUILayoutOption[] options10 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("Exp +30", options10))
			{
				gameState.AddExp(30);
			}
			GUILayoutOption[] options11 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("Exp +100", options11))
			{
				gameState.AddExp(100);
			}
			GUILayout.EndHorizontal();
			GUILayoutOption[] options12 = Array.Empty<GUILayoutOption>();
			bool flag = GUILayout.Button("reset session (pulse/lvup flag clr)", options12);
			bool flag2 = !flag;
			object obj2 = 0;
			if (!flag2)
			{
				gameState.levelUpThisSession = false;
				gameState.expFullNotified = false;
				StatusHeartsUI statusHeartsUI = UnityEngine.Object.FindFirstObjectByType<StatusHeartsUI>();
				bool flag3 = statusHeartsUI != null;
				bool flag4 = !flag3;
				obj2 = 0;
				if (!flag4)
				{
					bool flag5 = statusHeartsUI.obediencePulse != null;
					bool flag6 = !flag5;
					obj2 = 0;
					if (!flag6)
					{
						statusHeartsUI.obediencePulse.StopPulse();
						obj2 = 0;
					}
				}
			}
			GUILayoutOption[] array3 = Array.Empty<GUILayoutOption>();
			float num4 = GUILayout.HorizontalSlider(gameState.arousal, 0f, 100f, array3);
			gameState.arousal = (int)num4;
			string text7 = $"  Arousal: {gameState.arousal}";
			GUILayoutOption[] options13 = Array.Empty<GUILayoutOption>();
			GUILayout.Label(text7, options13);
			GUILayoutOption[] options14 = Array.Empty<GUILayoutOption>();
			float orgasm = GUILayout.HorizontalSlider(gameState.orgasm, 0f, 100f, options14);
			gameState.orgasm = orgasm;
			string text8 = gameState.FormatOrgasm();
			string text9 = "  Orgasm: " + text8;
			GUILayoutOption[] options15 = Array.Empty<GUILayoutOption>();
			GUILayout.Label(text9, options15);
			GUILayout.Space(8f);
			GUILayoutOption[] options16 = Array.Empty<GUILayoutOption>();
			GUILayout.Label("Guest Status (debug):", options16);
			for (int i = 0; i < 4; i++)
			{
				GuestGameState guestGameState = gameState.guests[i];
				GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
				string text10 = $"Slot {i + 1}:";
				GUILayout.Label(text10, GUILayout.Width(50f));
				string text12 = (guestGameState.isOccupied ? ((GuestGender)guestGameState.gender).ToString() : "Empty");
				if (GUILayout.Button(text12, GUILayout.Width(50f)))
				{
					if (guestGameState.isOccupied)
					{
						if (guestGameState.gender != GuestGender.M)
						{
							guestGameState.isOccupied = false;
							guestGameState.gender = GuestGender.None;
						}
						else
						{
							guestGameState.gender = GuestGender.F;
						}
					}
					else
					{
						guestGameState.isOccupied = true;
						guestGameState.gender = GuestGender.M;
					}
				}
				if (GUILayout.Button("sus+10", GUILayout.Width(80f)))
				{
					guestGameState.suspicion = Mathf.Min(100f, guestGameState.suspicion + 10f);
				}
				if (GUILayout.Button("Face↑", GUILayout.Width(60f)))
				{
					switch (guestGameState.face1State)
					{
					case GuestFace1State.Idle:
						guestGameState.face1State = GuestFace1State.Glance;
						break;
					case GuestFace1State.Glance:
						guestGameState.face1State = GuestFace1State.Curious;
						break;
					case GuestFace1State.Curious:
						guestGameState.face1State = GuestFace1State.Suspecting;
						break;
					default:
						guestGameState.face1State = GuestFace1State.Glance;
						break;
					}
				}
				GUILayout.EndHorizontal();
			}
			GUILayout.Space(8f);
			GUILayoutOption[] options17 = Array.Empty<GUILayoutOption>();
			GUILayout.Label("Covering intent (debug):", options17);
			GUILayoutOption[] options18 = Array.Empty<GUILayoutOption>();
			GUILayout.BeginHorizontal(options18);
			GUILayoutOption[] options19 = Array.Empty<GUILayoutOption>();
			bool isCoveringBoobs = GUILayout.Toggle(gameState.isCoveringBoobs, "Pussy/Boobs", options19);
			gameState.isCoveringBoobs = isCoveringBoobs;
			GUILayoutOption[] options20 = Array.Empty<GUILayoutOption>();
			bool isCoveringAss = GUILayout.Toggle(gameState.isCoveringAss, "Butt", options20);
			gameState.isCoveringAss = isCoveringAss;
			GUILayout.EndHorizontal();
			GUILayoutOption[] options21 = Array.Empty<GUILayoutOption>();
			if (GUILayout.Button("Reselect Arm", options21))
			{
				DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				DanaArmSelector.ApplyArm(dana, gameState);
			}
			GUILayout.EndScrollView();
			GUILayout.EndArea();
		}
	}
}
