using UnityEngine;

public class SetActive : MonoBehaviour
{
	public void True()
	{
		Transform transform = base.transform;
		GameObject gameObject = transform.gameObject;
		gameObject.SetActive(value: true);
	}

	public void False()
	{
		PCPowerToggle component = GetComponent<PCPowerToggle>();
		if (component != null && component.enabled)
		{
			component.PowerOff();
			return;
		}
		Transform transform = base.transform;
		GameObject gameObject = transform.gameObject;
		gameObject.SetActive(value: false);
	}
}
