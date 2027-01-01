using System;
using Reception.Controllers;
using Reception.Data;
using Reception.UI;
using UnityEngine;

namespace Reception.Utils
{
	public class TurnManagerDebugUI : MonoBehaviour
	{
		private Vector2 scrollPosition;

		private void OnGUI()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			GameState gameState = ((GameStateManager.Instance == null) ? null : gameStateManager.State);
			if (!(TurnManager.Instance != null) || gameState == null)
			{
				return;
			}
			int height = Screen.height;
			int num = height - 20;
			float width = 480f;
			if (num >= 700)
			{
				width = Screen.width - 20;
			}
			GUISkin skin = GUI.skin;
			GUIStyle box = skin.box;
			GUILayout.BeginArea(new Rect(10f, 10f, width, num), box);
			scrollPosition = GUILayout.BeginScrollView(scrollPosition, Array.Empty<GUILayoutOption>());
			GUILayout.Label("=== Turn Manager Debug ===", Array.Empty<GUILayoutOption>());
			GUILayout.Label($"Turn: {TurnManager.Instance.TurnNumber}", Array.Empty<GUILayoutOption>());
			string text2 = TurnManager.FormatTime(gameState.timeLeftSeconds);
			GUILayout.Label("Time Left: " + text2, Array.Empty<GUILayoutOption>());
			GUILayout.Label($"Ended: {TurnManager.Instance.IsEnded}", Array.Empty<GUILayoutOption>());
			GUILayout.Space(8f);
			GUILayout.Label("Heart value (Debug):", Array.Empty<GUILayoutOption>());
			float num2 = GUILayout.HorizontalSlider(gameState.obedienceLevel, 1f, 30f, Array.Empty<GUILayoutOption>());
			gameState.obedienceLevel = (int)num2;
			GUILayout.Label($"  Lv: {gameState.obedienceLevel}", Array.Empty<GUILayoutOption>());
			float num3 = GUILayout.HorizontalSlider(gameState.obedienceExp, 0f, 100f, Array.Empty<GUILayoutOption>());
			gameState.obedienceExp = (int)num3;
			GUILayout.Label($"  Exp: {gameState.obedienceExp}", Array.Empty<GUILayoutOption>());
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			if (GUILayout.Button("Exp +30", Array.Empty<GUILayoutOption>()))
			{
				gameState.AddExp(30);
			}
			if (GUILayout.Button("Exp +100", Array.Empty<GUILayoutOption>()))
			{
				gameState.AddExp(100);
			}
			GUILayout.EndHorizontal();
			if (GUILayout.Button("reset session (pulse/lvup flag clr)", Array.Empty<GUILayoutOption>()))
			{
				gameState.levelUpThisSession = false;
				gameState.expFullNotified = false;
				StatusHeartsUI statusHeartsUI = UnityEngine.Object.FindFirstObjectByType<StatusHeartsUI>();
				if (statusHeartsUI != null && statusHeartsUI.obediencePulse != null)
				{
					statusHeartsUI.obediencePulse.StopPulse();
				}
			}
			float num4 = GUILayout.HorizontalSlider(gameState.arousal, 0f, 100f, Array.Empty<GUILayoutOption>());
			gameState.arousal = (int)num4;
			GUILayout.Label($"  Arousal: {gameState.arousal}", Array.Empty<GUILayoutOption>());
			float orgasm = GUILayout.HorizontalSlider(gameState.orgasm, 0f, 100f, Array.Empty<GUILayoutOption>());
			gameState.orgasm = orgasm;
			string text8 = gameState.FormatOrgasm();
			GUILayout.Label("  Orgasm: " + text8, Array.Empty<GUILayoutOption>());
			GUILayout.Space(8f);
			GUILayout.Label("Guest Status (debug):", Array.Empty<GUILayoutOption>());
			for (int i = 0; i < 4; i++)
			{
				GuestGameState guestGameState = gameState.guests[i];
				GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
				GUILayout.Label($"Slot {i + 1}:", GUILayout.Width(50f));
				string text12 = guestGameState.isOccupied ? guestGameState.gender.ToString() : "Empty";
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
					case GuestFace1State.Suspecting:
						guestGameState.face1State = GuestFace1State.Bareta;
						break;
					default:
						guestGameState.face1State = GuestFace1State.Idle;
						break;
					}
				}
				GUILayout.EndHorizontal();
			}
			GUILayout.Space(8f);
			GUILayout.Label("Covering intent (debug):", Array.Empty<GUILayoutOption>());
			GUILayout.BeginHorizontal(Array.Empty<GUILayoutOption>());
			bool isCoveringBoobs = GUILayout.Toggle(gameState.isCoveringBoobs, "Pussy/Boobs", Array.Empty<GUILayoutOption>());
			gameState.isCoveringBoobs = isCoveringBoobs;
			bool isCoveringAss = GUILayout.Toggle(gameState.isCoveringAss, "Butt", Array.Empty<GUILayoutOption>());
			gameState.isCoveringAss = isCoveringAss;
			GUILayout.EndHorizontal();
			if (GUILayout.Button("Reselect Arm", Array.Empty<GUILayoutOption>()))
			{
				DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				DanaArmSelector.ApplyArm(dana, gameState);
			}
			GUILayout.EndScrollView();
			GUILayout.EndArea();
		}
	}
}
