using System;
using UnityEngine;
using UnityEngine.UI;

[Serializable]
public class CustomerSlot
{
	[Header("customer object")]
	public GameObject customerObject;

	public Image customerImage;

	[Header("chair position")]
	public bool isLeftFacing;

	public bool canArinSit = true;

	public Vector3 arinPosition;

	[Header("arin state")]
	public bool isActive;

	public bool isArin;
}
