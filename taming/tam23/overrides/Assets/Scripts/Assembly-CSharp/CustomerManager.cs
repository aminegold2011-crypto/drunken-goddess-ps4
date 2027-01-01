// tam23 audit annotation (HYPOTHESIS): a53 independent uninit-read-local scan of lifted
// CustomerManager.il found 3 methods / 3 locals read without stores: SpawnCustomers local 36
// (object), CreateArinInSlot local 10 (object), CreateCustomerInSlot local 10 (object).
// The candidate restores the lost Vector3/Color operands from slot fields (arinPosition /
// customerImage.color); those restorations are HYPOTHESIS, not directly observed in IL.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class CustomerManager : MonoBehaviour
{
	[Header("Customer Slots")]
	[SerializeField]
	private CustomerSlot[] customerSlots = new CustomerSlot[4];

	[Header("Arin Object")]
	[SerializeField]
	private GameObject arinObject;

	private void Start()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (nowPlayer._shopState == 0)
		{
			InitializeCustomerSlots();
			SpawnCustomers();
		}
	}

	private void InitializeCustomerSlots()
	{
		for (int i = 0; i < customerSlots.Length; i++)
		{
			if (customerSlots[i] == null)
			{
				continue;
			}
			if (customerSlots[i].customerObject != null)
			{
				customerSlots[i].customerObject.SetActive(value: false);
				if (customerSlots[i].customerImage == null)
				{
					customerSlots[i].customerImage = customerSlots[i].customerObject.GetComponent<Image>();
				}
			}
			customerSlots[i].isActive = false;
			if (i != 3)
			{
				customerSlots[i].canArinSit = true;
				if (customerSlots[i].customerObject != null)
				{
					Vector3 position = customerSlots[i].customerObject.transform.position;
					customerSlots[i].arinPosition.x = position.x;
					customerSlots[i].arinPosition.z = position.z;
				}
			}
			else
			{
				customerSlots[3].canArinSit = false;
			}
		}
		if (arinObject != null)
		{
			arinObject.SetActive(value: false);
		}
	}

	// HYPOTHESIS (tam23 annotation): lifted IL local 36 (object) is read uninitialised; the lost position/active operand is restored from customerSlots/arinObject fields.
	public void SpawnCustomers()
	{
		for (int i = 0; i < customerSlots.Length; i++)
		{
			CustomerSlot customerSlot = customerSlots[i];
			if (customerSlots[i] != null)
			{
				if (customerSlot.customerObject != null)
				{
					customerSlot.customerObject.SetActive(value: false);
				}
				customerSlot.isActive = false;
			}
		}
		if (arinObject != null)
		{
			arinObject.SetActive(value: false);
		}
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (!nowPlayer.lobbyCustomersRolled)
		{
			RollCustomerLayout(nowPlayer);
		}
		if (nowPlayer.lobbyArinSlot >= 0)
		{
			int lobbyArinSlot = nowPlayer.lobbyArinSlot;
			CustomerSlot customerSlot2 = customerSlots[lobbyArinSlot];
			if (customerSlots[lobbyArinSlot] != null && arinObject != null)
			{
				arinObject.transform.position = customerSlots[lobbyArinSlot].arinPosition;
				arinObject.SetActive(value: true);
				customerSlot2.isActive = true;
				customerSlot2.isArin = true;
				if (customerSlot2.customerObject != null)
				{
					customerSlot2.customerObject.SetActive(value: false);
				}
			}
		}
		for (int j = 0; j < customerSlots.Length; j++)
		{
			bool[] lobbyCustomerSlots = nowPlayer.lobbyCustomerSlots;
			if (j >= lobbyCustomerSlots.Length)
			{
				break;
			}
			if (lobbyCustomerSlots[j])
			{
				CreateCustomerInSlot(j);
			}
		}
		DataManager instance2 = DataManager.instance;
		PlayerData nowPlayer2 = instance2.nowPlayer;
		if (!nowPlayer2.opening)
		{
			arinObject.SetActive(value: false);
		}
	}

	private void RollCustomerLayout(PlayerData p)
	{
		List<int> list = new List<int> { 0, 1, 2, 3 };
		List<int> list2 = new List<int> { 0, 1, 2 };
		Array.Clear(p.lobbyCustomerSlots, 0, p.lobbyCustomerSlots.Length);
		p.lobbyArinSlot = list2[UnityEngine.Random.Range(0, list2.Count)];
		list.Remove(p.lobbyArinSlot);
		int num = UnityEngine.Random.Range(1, list.Count + 1);
		for (int i = 0; i < num; i++)
		{
			int item = list[UnityEngine.Random.Range(0, list.Count)];
			list.Remove(item);
			p.lobbyCustomerSlots[item] = true;
		}
		p.lobbyCustomersRolled = true;
	}

	// HYPOTHESIS (tam23 annotation): lifted IL local 10 (object) is read uninitialised; restored from slot.arinPosition.
	private void CreateArinInSlot(int slotIndex)
	{
		CustomerSlot customerSlot = customerSlots[slotIndex];
		if (customerSlots[slotIndex] != null && arinObject != null)
		{
			arinObject.transform.position = customerSlots[slotIndex].arinPosition;
			arinObject.SetActive(value: true);
			customerSlot.isActive = true;
			customerSlot.isArin = true;
			if (customerSlot.customerObject != null)
			{
				customerSlot.customerObject.SetActive(value: false);
			}
		}
	}

	// HYPOTHESIS (tam23 annotation): lifted IL local 10 (object) is read uninitialised; the lost Color operand is restored as Color.white.
	private void CreateCustomerInSlot(int slotIndex)
	{
		CustomerSlot customerSlot = customerSlots[slotIndex];
		if (customerSlots[slotIndex] != null && customerSlot.customerObject != null)
		{
			customerSlot.customerObject.SetActive(value: true);
			customerSlot.isActive = true;
			if (customerSlot.customerImage != null)
			{
				customerSlot.customerImage.color = Color.white;
			}
		}
	}

	private void ClearAllCustomers()
	{
		for (int i = 0; i < customerSlots.Length; i++)
		{
			CustomerSlot customerSlot = customerSlots[i];
			if (customerSlots[i] != null)
			{
				if (customerSlot.customerObject != null)
				{
					customerSlot.customerObject.SetActive(value: false);
				}
				customerSlot.isActive = false;
			}
		}
		if (arinObject != null)
		{
			arinObject.SetActive(value: false);
		}
	}
}
