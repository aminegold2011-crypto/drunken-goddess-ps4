using System;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class GuestInfoRow : MonoBehaviour
	{
		public Text slotNumberText;

		public Text genderText;

		public Text suspicionText;

		public Text statusText;

		public void UpdateRow(int slotIndex, GuestGameState guest)
		{
			if (slotNumberText != null)
			{
				slotNumberText.text = slotIndex.ToString();
			}
			// HYPOTHESIS: Cpp2IL lost the Color literals loaded from 0x181F44AB0 / 0x181F44CC0.
			// Yellow/white/red/green palette reconstructed from the IL channel literals
			// (4/255, 235/255, 1 and 0/1 flags).
			Color defaultColor = Color.white;
			Color pendingColor = new Color(1f, 235f / 255f, 4f / 255f, 1f);
			if (slotNumberText != null)
			{
				Color slotColor = defaultColor;
				if (guest != null && guest.isOccupied)
				{
					if (guest.route1TriggerTime < 0f && !guest.route1Used)
					{
						slotColor = defaultColor;
					}
					else if (guest.route1Outcome == Route1Outcome.Success)
					{
						slotColor = Color.green;
					}
					else if (guest.route1Outcome == Route1Outcome.Fail)
					{
						slotColor = Color.red;
					}
					else
					{
						slotColor = pendingColor;
					}
				}
				slotNumberText.color = slotColor;
			}
			if (guest == null || !guest.isOccupied)
			{
				if (genderText != null)
				{
					genderText.text = "-";
				}
				if (suspicionText != null)
				{
					suspicionText.text = "-";
				}
				if (statusText != null)
				{
					statusText.text = "";
				}
				return;
			}
			if (genderText != null)
			{
				string key = ((guest.gender == GuestGender.M) ? "guest.male" : "guest.female");
				genderText.text = LangManager.T(key);
				Color genderColor = defaultColor;
				if (guest.route1Status == GuestRoute1Status.Approaching || guest.route1Status == GuestRoute1Status.AtCounter || guest.route1Status == GuestRoute1Status.Returning)
				{
					genderColor = ((!guest.isRoute2Active) ? defaultColor : pendingColor);
				}
				genderText.color = genderColor;
			}
			if (suspicionText != null)
			{
				suspicionText.text = string.Format("{0} {1:F1}%", LangManager.T("guest.suspicion_label"), guest.suspicion);
			}
			if (statusText != null)
			{
				statusText.text = GetStatusText(guest);
			}
		}

		private string GetStatusText(GuestGameState guest)
		{
			if (guest == null)
			{
				return null;
			}
			if (guest.isExposed)
			{
				return LangManager.T("guest.status.exposed");
			}
			switch (guest.route1Status)
			{
			case GuestRoute1Status.Approaching:
				return LangManager.T("guest.status.approaching");
			case GuestRoute1Status.AtCounter:
				return LangManager.T("guest.status.at_counter");
			case GuestRoute1Status.Returning:
				return LangManager.T("guest.status.returning");
			}
			switch (guest.face1State)
			{
			case GuestFace1State.Idle:
				return LangManager.T("guest.status.waiting");
			case GuestFace1State.Glance:
				return LangManager.T("guest.status.glancing");
			case GuestFace1State.Curious:
				return LangManager.T("guest.status.curious");
			case GuestFace1State.Suspecting:
				return LangManager.T("guest.status.suspecting");
			default:
				return "";
			}
		}
	}
}
