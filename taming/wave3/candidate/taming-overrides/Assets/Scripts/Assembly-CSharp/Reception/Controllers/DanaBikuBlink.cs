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

		// Reconstructed from recovered Assembly-CSharp.dll IL (DanaBikuBlink::SetBiku RVA 0xfbad4).
		// The Cpp2IL "Unmanaged memory load: [1829A6AA1]" artifact expanded to an always-true
		// check with no surviving load; the visible IL for the method body is:
		//   danaController = this.dana; bikuOn = on;
		//   state = danaController.State; if (state != null && state.attachments != null)
		//   state.attachments.Set("Biku", on);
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
					danaPoseState.attachments.Set("Biku", active: false);
				}
			}
		}
	}
}
