using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public class DanaBikuBlink : MonoBehaviour
	{
		public DanaController dana;

		private bool bikuOn;

		private float nextToggleAt;

		private void Awake()
		{
			if (dana == null)
			{
				dana = Object.FindFirstObjectByType<DanaController>();
			}
		}

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if (GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			bool flag = dana == null;
			if (flag)
			{
				return;
			}
			if (gameState.isAfterOrgasm == flag && gameState.vibeMeltdown == flag)
			{
				if (bikuOn != flag)
				{
					SetBiku(false);
				}
				return;
			}
			float time = Time.time;
			if (!(time < nextToggleAt))
			{
				SetBiku(!bikuOn);
				nextToggleAt = Time.time + Random.Range(0.1f, 0.3f);
			}
		}

		private void SetBiku(bool on)
		{
			DanaController danaController = dana;
			bikuOn = on;
			DanaPoseState danaPoseState = danaController.State;
			if (danaController.State != null && danaPoseState.attachments != null)
			{
				danaPoseState.attachments.Set("Biku", on);
			}
		}

		private void OnDisable()
		{
			if (bikuOn)
			{
				DanaController danaController = dana;
				bikuOn = false;
				DanaPoseState danaPoseState = danaController.State;
				if (danaController.State != null && danaPoseState.attachments != null)
				{
					danaPoseState.attachments.Set("Biku", false);
				}
			}
		}
	}
}
