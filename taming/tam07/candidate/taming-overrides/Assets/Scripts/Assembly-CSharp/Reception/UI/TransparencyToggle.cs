using Reception.Controllers;
using UnityEngine;
using UnityEngine.EventSystems;

namespace Reception.UI
{
	public class TransparencyToggle : MonoBehaviour, IPointerDownHandler, IEventSystemHandler, IPointerUpHandler
	{
		private const float TransparentAlpha = 0.5f;

		private bool isHeld;

		private Transform danaRoot;

		private Transform playerRoot;

		private void Start()
		{
			Transform transform = Object.FindFirstObjectByType<DanaController>()?.transform;
			danaRoot = transform;
			PlayerController playerController = Object.FindFirstObjectByType<PlayerController>();
			Transform transform2 = null;
			if (playerController != null)
			{
				transform2 = playerController.transform;
			}
			playerRoot = transform2;
		}

		public void OnPointerDown(PointerEventData eventData)
		{
			isHeld = true;
		}

		public void OnPointerUp(PointerEventData eventData)
		{
			isHeld = false;
			Restore(danaRoot);
			Restore(playerRoot);
		}

		private void OnDisable()
		{
			if (isHeld)
			{
				isHeld = false;
				Restore(danaRoot);
				Restore(playerRoot);
			}
		}

		private void LateUpdate()
		{
			if (isHeld)
			{
				ClampAlpha(danaRoot);
				ClampAlpha(playerRoot);
			}
		}

		private void ClampAlpha(Transform root)
		{
			if (!(root != null))
			{
				return;
			}
			SpriteRenderer[] componentsInChildren = root.GetComponentsInChildren<SpriteRenderer>(includeInactive: false);
			for (int i = 0; i < componentsInChildren.Length; i++)
			{
				if (componentsInChildren[i].color.a > TransparentAlpha)
				{
					Color color = componentsInChildren[i].color;
					color.a = TransparentAlpha;
					componentsInChildren[i].color = color;
				}
			}
		}

		private void RestoreAll()
		{
			Restore(danaRoot);
			Restore(playerRoot);
		}

		private void Restore(Transform root)
		{
			if (root != null)
			{
				SpriteRenderer[] componentsInChildren = root.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
				for (int i = 0; i < componentsInChildren.Length; i++)
				{
					Color color = componentsInChildren[i].color;
					color.a = 1f;
					componentsInChildren[i].color = color;
				}
			}
		}
	}
}
