using UnityEngine;
using UnityEngine.EventSystems;

namespace WRMY.Lobby
{
	public class ChoiceRowHover : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
	{
		private const float HoverScale = 1.04f;

		private const float Speed = 12f;

		private float _target = 1f;

		public void OnPointerEnter(PointerEventData e)
		{
			_target = HoverScale;
		}

		public void OnPointerExit(PointerEventData e)
		{
			_target = 1f;
		}

		private void Update()
		{
			Vector3 localScale = transform.localScale;
			float num = Time.unscaledDeltaTime * (0f - Speed);
			float t = 1f - Mathf.Exp(num);
			t = Mathf.Clamp01(t);
			Vector3 targetScale = new Vector3(_target, _target, _target);
			transform.localScale = Vector3.Lerp(localScale, targetScale, t);
		}
	}
}
