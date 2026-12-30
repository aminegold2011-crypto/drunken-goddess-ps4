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
			if (slotNumberText != null)
			{
				if (guest != null && guest.isOccupied)
				{
					if (0f > guest.route1TriggerTime && !guest.route1Used)
					{
						// Source: unmanaged metadata load [181F44AB0] (static Color could not be resolved by Cpp2IL); using white as fallback.
						slotNumberText.color = Color.white;
					}
					else if (guest.route1Outcome == Route1Outcome.Success)
					{
						slotNumberText.color = new Color(0f, 1f, 0f, 1f);
					}
					else if (guest.route1Outcome == Route1Outcome.Fail)
					{
						slotNumberText.color = new Color(0f, 0f, 1f, 1f);
					}
					else
					{
						slotNumberText.color = new Color(4f / 255f, 235f / 255f, 1f, 1f);
					}
				}
				else
				{
					// Source: unmanaged metadata load [181F44CC0]; fallback white.
					slotNumberText.color = Color.white;
				}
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
				genderText.text = LangManager.T((guest.gender == GuestGender.M) ? "guest.male" : "guest.female");
				if (guest.route1Status == GuestRoute1Status.Approaching || guest.route1Status == GuestRoute1Status.AtCounter || guest.route1Status == GuestRoute1Status.Returning)
				{
					genderText.color = (guest.isRoute2Active ? new Color(0f, 0f, 1f, 1f) : new Color(0f, 0f, 0f, 1f));
				}
				else
				{
					// Source: unmanaged metadata load [181F44CC0]; fallback white.
					genderText.color = Color.white;
				}
			}
			if (suspicionText != null)
			{
				suspicionText.text = $"{LangManager.T("guest.suspicion_label")} {guest.suspicion:F1}%";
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
				throw new NullReferenceException();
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
			case GuestFace1State.Bareta:
				return LangManager.T("guest.status.exposed");
			default:
				return "";
			}
		}
	}
}
