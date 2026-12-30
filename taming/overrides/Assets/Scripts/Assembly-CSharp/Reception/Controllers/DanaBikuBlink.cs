using Cpp2ILInjected;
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
				DanaController danaController = Object.FindFirstObjectByType<DanaController>();
				dana = danaController;
			}
		}

		private void Update()
		{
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
			bool flag = dana == null;
			if (flag)
			{
				return;
			}
			if (gameState.isAfterOrgasm == flag && gameState.vibeMeltdown == flag)
			{
				if (bikuOn != flag)
				{
					SetBiku(on: false);
				}
				return;
			}
			float time = Time.time;
			if (!(time < nextToggleAt))
			{
				bool biku = !bikuOn;
				SetBiku(biku);
				float time2 = Time.time;
				float num = Random.Range(0.1f, 0.3f);
				float num2 = num + time2;
				nextToggleAt = num2;
			}
		}

		private void SetBiku(bool on)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AA1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AA1]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				DanaController danaController = dana;
				bikuOn = false;
				DanaPoseState danaPoseState = danaController.State;
				if (danaController.State != null && danaPoseState.attachments != null)
				{
					danaPoseState.attachments.Set("Biku", active: false);
				}
			}
		}
	}
}
