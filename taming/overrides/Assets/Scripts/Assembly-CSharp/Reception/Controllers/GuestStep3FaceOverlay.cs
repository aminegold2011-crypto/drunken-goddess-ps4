using Reception.Data;
using UnityEngine;

namespace Reception.Controllers
{
	public class GuestStep3FaceOverlay : MonoBehaviour
	{
		[Tooltip("Guest_step3 object (auto-found by name if left empty)")]
		public Transform step3Root;

		private const float WtfSeconds = 3f;

		private const int FaceSortingOrder = 1101;

		private static readonly string[] AllFaces = new string[6] { "GuestFace_wtf_F", "GuestFace_Cum", "GuestFace_Bj", "GuestFace_MyDick", "GuestFace_hot", "GuestFace_wtf" };

		private bool prevExposedAtStep3;

		private int prevStep3Slot = -1;

		private float wtfUntil = -1f;

		private void Awake()
		{
			if (step3Root == null)
			{
				GameObject gameObject = GameObject.Find("Guest_step3");
				if (gameObject != null)
				{
					step3Root = gameObject.transform;
				}
			}
			ApplyFaceSortingAll();
		}

		private void ApplyFaceSortingAll()
		{
			if (!(step3Root != null))
			{
				return;
			}
			for (int i = 0; i < step3Root.childCount; i++)
			{
				Transform child = step3Root.GetChild(i);
				for (int j = 0; j < AllFaces.Length; j++)
				{
					if (child.name == AllFaces[j])
					{
						SpriteRenderer[] componentsInChildren = child.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
						for (int k = 0; k < componentsInChildren.Length; k++)
						{
							componentsInChildren[k].sortingOrder = 1101;
						}
						break;
					}
				}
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
			if (gameStateManager.State == null || !(step3Root != null))
			{
				return;
			}
			GuestGameState guestGameState = null;
			int num = -1;
			if (gameState.guests != null)
			{
				GuestGameState[] guests = gameState.guests;
				for (int i = 0; i < guests.Length; i++)
				{
					GuestGameState guestGameState2 = guests[i];
					if (guestGameState2 != null && guestGameState2.isOccupied && guestGameState2.route1Status == GuestRoute1Status.AtCounter)
					{
						guestGameState = guestGameState2;
						num = i;
						break;
					}
				}
			}
			string face = null;
			if (guestGameState == null)
			{
				prevStep3Slot = -1;
				prevExposedAtStep3 = false;
			}
			else
			{
				if (num != prevStep3Slot)
				{
					prevStep3Slot = num;
					prevExposedAtStep3 = guestGameState.isExposed;
					wtfUntil = -1f;
				}
				if (guestGameState.isExposed && !prevExposedAtStep3)
				{
					wtfUntil = Time.time + 3f;
				}
				prevExposedAtStep3 = guestGameState.isExposed;
				bool flag = gameState.isAfterOrgasm || gameState.vibeMeltdown;
				if (guestGameState.gender == GuestGender.F)
				{
					face = "GuestFace_wtf_F";
				}
				else if (guestGameState.pendingReturnAfterMyDick)
				{
					face = "GuestFace_Cum";
				}
				else if (gameState.isInBlowjob || gameState.isBlowjobInProgress)
				{
					face = "GuestFace_Bj";
				}
				else if (guestGameState.actionState == GuestActionState.MyDick)
				{
					face = "GuestFace_MyDick";
				}
				else if (flag)
				{
					face = "GuestFace_wtf";
				}
				else if (guestGameState.isExposed)
				{
					face = ((wtfUntil > Time.time) ? "GuestFace_wtf" : "GuestFace_hot");
				}
			}
			SetFace(face);
		}

		private void SetFace(string name)
		{
			if (!(step3Root != null))
			{
				return;
			}
			for (int i = 0; i < step3Root.childCount; i++)
			{
				Transform child = step3Root.GetChild(i);
				for (int j = 0; j < AllFaces.Length; j++)
				{
					if (!(child.name == AllFaces[j]))
					{
						continue;
					}
					bool flag = name != null && child.name == name;
					if (child.gameObject.activeSelf != flag)
					{
						child.gameObject.SetActive(flag);
						if (flag)
						{
							SpriteRenderer[] componentsInChildren = child.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
							for (int k = 0; k < componentsInChildren.Length; k++)
							{
								componentsInChildren[k].sortingOrder = 1101;
							}
							Debug.Log("[Step3Face] " + child.name + " ON");
						}
					}
					break;
				}
			}
		}

		public GuestStep3FaceOverlay()
		{
		}
	}
}
