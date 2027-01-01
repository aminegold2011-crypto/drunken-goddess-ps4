// tam23 audit annotation (HYPOTHESIS): a53 independent uninit-read-local scan of lifted
// DanaAssShakeVisual.il found 3 methods / 5 locals read without stores: AlternateLoop MoveNext
// local 57 (object), SetSpriteAlpha local 2 (object), ClearShakeAttachments locals 10 (string),
// 23 (List<string>.Enumerator) and 25 (string). The candidate restores the lost Color
// (new Color(r,g,b,alpha)), target-name / active-name operands and enumerator; these restorations
// are HYPOTHESIS (Cpp2IL IL loss), not directly observed in IL.
using System;
using System.Collections;
using System.Collections.Generic;
using DG.Tweening;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public class DanaAssShakeVisual : MonoBehaviour
	{
		private Coroutine running;

		private string currentSitaToken;

		private const float FADE_DURATION = 0.25f;

		public static DanaAssShakeVisual Instance { get; private set; }

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				GameObject obj = gameObject;
				UnityEngine.Object.Destroy(obj);
			}
			else
			{
				Instance = this;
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
			if (gameState.isAssShaking)
			{
				if (running == null)
				{
					running = StartCoroutine(AlternateLoop());
					return;
				}
				if (gameState.isAssShaking)
				{
					return;
				}
			}
			if (running != null)
			{
				StopCoroutine(running);
				running = null;
				ClearShakeAttachments();
			}
		}

		// HYPOTHESIS (tam23 annotation): lifted AlternateLoop MoveNext reads local 57 (object) uninitialised (lost sprite/target-name operand).
		private IEnumerator AlternateLoop()
		{
			int toggle = 0;
			while (true)
			{
				GameStateManager gameStateManager = GameStateManager.Instance;
				if (gameStateManager == null || gameStateManager.State == null)
				{
					yield break;
				}
				DanaController dana = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				if (dana == null || dana.State == null || dana.State.spermOnDress == null)
				{
					yield break;
				}
				string sitaToken = GetSitaToken(OutfitState.Top1Bot2);
				if (currentSitaToken != sitaToken)
				{
					ClearShakeAttachments();
					currentSitaToken = sitaToken;
				}
				string targetName = ((toggle == 0) ? "ShakeAss1_" : "ShakeAss2_") + sitaToken;
				dana.State.spermOnDress.Set(targetName, true);
				SpriteRenderer sr = FindShakeAssSprite(dana, targetName);
				if (sr == null)
				{
					yield return new WaitForSeconds(0.5f);
				}
				else
				{
					SetSpriteAlpha(sr, 0f);
					yield return sr.DOFade(1f, 0.25f).SetEase(Ease.InOutSine).WaitForCompletion();
					yield return sr.DOFade(0f, 0.25f).SetEase(Ease.InOutSine).WaitForCompletion();
					SetSpriteAlpha(sr, 0f);
				}
				dana.State.spermOnDress.Set(targetName, false);
				toggle = 1 - toggle;
				dana = null;
				targetName = null;
				sr = null;
			}
		}

		private SpriteRenderer FindShakeAssSprite(DanaController dana, string name)
		{
			if (dana == null || dana.State == null || dana.State.spermOnDress == null)
			{
				return null;
			}
			Transform parent = dana.State.spermOnDress.parent;
			if (parent == null)
			{
				return null;
			}
			for (int i = 0; i < parent.childCount; i++)
			{
				Transform child = parent.GetChild(i);
				if (child != null && SingleSlot.NameMatches(child.name, name))
				{
					return child.GetComponent<SpriteRenderer>();
				}
			}
			return null;
		}

		// HYPOTHESIS (tam23 annotation): lifted IL reads local 2 (Color) uninitialised; restored as new Color(color.r, color.g, color.b, alpha) from sr.color.
		private void SetSpriteAlpha(SpriteRenderer sr, float alpha)
		{
			Color color = sr.color;
			sr.color = new Color(color.r, color.g, color.b, alpha);
		}

		// HYPOTHESIS (tam23 annotation): lifted IL reads locals 10 (string), 23 (enumerator) and 25 (string) uninitialised; restored from spermOnDress.GetActiveNames() and the ShakeAss prefix (raw IL ldstr "ShakeAss").
		private void ClearShakeAttachments()
		{
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if (danaController == null || danaController.State == null || danaController.State.spermOnDress == null)
			{
				return;
			}
			List<string> activeNames = danaController.State.spermOnDress.GetActiveNames();
			List<string> list = new List<string>(activeNames);
			foreach (string text in list)
			{
				if (text.StartsWith("ShakeAss"))
				{
					SpriteRenderer spriteRenderer = FindShakeAssSprite(danaController, text);
					if (spriteRenderer != null)
					{
						SetSpriteAlpha(spriteRenderer, 0f);
					}
					danaController.State.spermOnDress.Set(text, false);
				}
			}
		}

		private string GetSitaToken(OutfitState outfit)
		{
			(int, int) tuple = OutfitHelper.ToIndices(outfit);
			int num = tuple.Item2;
			if (num == 2)
			{
				return "sita2";
			}
			if (num == 1)
			{
				return "sita1";
			}
			return "sita0";
		}
	}
}
